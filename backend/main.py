"""Live selective multi-agent loop for capturing and analyzing meetings."""

import argparse
from datetime import date
import logging
import os
from pathlib import Path
import time
from typing import Any
from dotenv import load_dotenv

from backend.agents.actions import extract_actions
from backend.agents.capture import capture_chunk
from backend.agents.decisions import extract_decisions
from backend.agents.facts import extract_facts
from backend.agents.reminders import extract_reminders
from backend.agents.summary import generate_structured_summary
from backend.agents.transcribe import (
    parse_simulated_chunk,
    transcribe_audio_file,
    transcribe_chunk,
    translate_segment,
)
from backend.core.llm import LLMClient
from backend.core.store import MeetingStore

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("meeting-analyzer")


def _load_demo_chunks(path: str) -> list[str]:
    transcript_file = Path(path)
    if not transcript_file.exists():
        logger.warning("Sample transcript not found at %s. Waiting for UI input...", transcript_file)
        return []
    return [
        line.strip()
        for line in transcript_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _record_error(store: MeetingStore, agent: str, message: str) -> None:
    logger.error("[%s] %s", agent, message)
    store.add_llm_error(agent, message)


def _process_segment(
    text: str,
    language: str,
    translated_text: str,
    prefs: dict[str, Any],
    store: MeetingStore,
    llm: LLMClient,
    segment_ts: str = "",
    speaker: str | None = None,
) -> None:
    if prefs.get("enable_transcript", True):
        store.add_transcript(
            text,
            language=language,
            translated_text=translated_text,
            segment_ts=segment_ts,
            speaker=speaker,
        )
        logger.info("[transcript:%s] %s", language, text)
        if translated_text:
            logger.info("[translated->%s] %s", prefs.get("target_language", "English"), translated_text)

    enabled_agents = [
        name
        for name, key in (
            ("facts", "enable_facts"),
            ("decisions", "enable_decisions"),
            ("actions", "enable_actions"),
            ("reminders", "enable_reminders"),
            ("summary", "enable_summary"),
        )
        if prefs.get(key, True)
    ]
    if not enabled_agents:
        return

    if not llm.is_configured():
        _record_error(
            store,
            "llm",
            f"LLM provider '{llm.provider}' is not configured (set LLM_API_KEY or switch to local Ollama / llama-server).",
        )
        return

    analysis_text = translated_text or text
    counts = {"facts": 0, "decisions": 0, "actions": 0, "reminders": 0, "summary": 0}
    meeting_date = os.getenv("MEETING_DATE") or date.today().isoformat()

    if prefs.get("enable_facts", True):
        try:
            facts = extract_facts(analysis_text, llm, meeting_date=meeting_date)
            for fact in facts:
                store.add_fact(fact)
            counts["facts"] = len(facts)
        except Exception as exc:
            _record_error(store, "facts", str(exc))

    if prefs.get("enable_decisions", True):
        try:
            decisions = extract_decisions(analysis_text, llm, meeting_date=meeting_date)
            inserted_d = 0
            for dec in decisions:
                if store.add_decision(dec):
                    inserted_d += 1
            counts["decisions"] = inserted_d
        except Exception as exc:
            _record_error(store, "decisions", str(exc))

    if prefs.get("enable_actions", True):
        try:
            actions = extract_actions(analysis_text, llm, meeting_date=meeting_date)
            inserted = 0
            for action in actions:
                if store.add_action(action):
                    inserted += 1
            counts["actions"] = inserted
        except Exception as exc:
            _record_error(store, "actions", str(exc))

    if prefs.get("enable_reminders", True):
        try:
            reminders = extract_reminders(analysis_text, llm)
            for reminder in reminders:
                store.add_reminder(reminder)
            counts["reminders"] = len(reminders)
        except Exception as exc:
            _record_error(store, "reminders", str(exc))

    if prefs.get("enable_summary", True):
        try:
            previous_summary = store.get_latest_summary()
            structured = generate_structured_summary(previous_summary, analysis_text, llm)
            if structured.overview:
                store.save_summary(
                    structured.overview,
                    key_points=structured.key_points,
                    topics=structured.topics,
                )
                counts["summary"] = 1
        except Exception as exc:
            _record_error(store, "summary", str(exc))

    logger.info(
        "[agents:%s] +%d facts, +%d decisions, +%d actions, +%d reminders, summary=%s",
        ",".join(enabled_agents),
        counts["facts"],
        counts["decisions"],
        counts["actions"],
        counts["reminders"],
        "updated" if counts["summary"] else "skipped",
    )


def process_batch_segments(
    segments: list[dict[str, str]],
    prefs: dict[str, Any],
    store: MeetingStore,
    llm: LLMClient,
) -> dict[str, int]:
    """Store all transcribed segments and run enabled AI agents once on the combined text."""
    if not segments:
        return {"transcripts": 0, "facts": 0, "decisions": 0, "actions": 0, "reminders": 0, "summary": 0}

    if prefs.get("enable_transcript", True):
        for seg in segments:
            store.add_transcript(
                seg["text"],
                language=seg.get("language", "unknown"),
                translated_text=seg.get("translated_text", ""),
                segment_ts=seg.get("timestamp", ""),
                speaker=seg.get("speaker") or None,
            )

    combined_text = "\n".join(
        (seg.get("translated_text") or seg["text"]).strip()
        for seg in segments
        if seg.get("text", "").strip()
    )
    if not combined_text:
        return store.get_counts()

    batch_prefs = {**prefs, "enable_transcript": False}
    _process_segment(combined_text, "multi", "", batch_prefs, store, llm)
    return store.get_counts()


def run_live_loop(
    mode: str | None = None,
    use_mock: bool = False,
    reset_db: bool = False,
    run_once: bool = False,
) -> None:
    db_path = os.getenv("DB_PATH", "storage/data/meetings.db")
    demo_path = os.getenv("DEMO_TRANSCRIPT_PATH", "backend/sample_multilingual.txt")
    chunk_seconds = float(os.getenv("AUDIO_CHUNK_SECONDS", "4"))
    sample_rate = int(os.getenv("AUDIO_SAMPLE_RATE", "16000"))
    loop_interval = float(os.getenv("LOOP_INTERVAL_SECONDS", "2"))

    store = MeetingStore(db_path)
    if reset_db:
        store.clear_meeting_data(include_pending=False)
        logger.info("[store] Cleared previous meeting data.")

    llm = LLMClient(provider_override="mock" if use_mock else None)
    demo_chunks = _load_demo_chunks(demo_path)
    demo_idx = 0

    prefs = store.get_preferences()
    active_source = (mode or prefs.get("audio_source") or os.getenv("INPUT_MODE", "demo")).lower()
    model_label = (
        llm.api_model
        if llm.provider in ("api", "gemini", "local")
        else (llm.ollama_model if llm.provider == "ollama" else "deterministic-mock")
    )
    logger.info("Meeting Analyzer backend started | source=%s | llm=%s (%s)", active_source, llm.provider, model_label)

    ok, status_msg = llm.check_connection()
    if not ok:
        _record_error(store, "llm-startup", status_msg)
    else:
        store.clear_llm_errors()
        logger.info("[llm] %s", status_msg)

    try:
        while True:
            prefs = store.get_preferences()
            source = (mode or prefs.get("audio_source") or os.getenv("INPUT_MODE", "demo")).lower()
            want_translation = bool(prefs.get("enable_translation", True))
            target_lang = str(prefs.get("target_language", "English"))

            text = ""
            language = "unknown"
            translated_text = ""

            queued = store.pop_pending_input()
            if queued:
                if queued.startswith("__AUDIO_FILE__:"):
                    audio_path = Path(queued.split("__AUDIO_FILE__:", 1)[1].strip())
                    try:
                        segments = transcribe_audio_file(
                            audio_path,
                            translate=want_translation,
                            target_language=target_lang,
                            llm=llm,
                            on_error=lambda ag, msg: _record_error(store, ag, msg),
                        )
                        if not segments:
                            logger.info("[audio] No speech detected in %s", audio_path.name)
                        for seg in segments:
                            _process_segment(
                                seg["text"],
                                seg["language"],
                                seg["translated_text"],
                                prefs,
                                store,
                                llm,
                                segment_ts=seg.get("timestamp", ""),
                                speaker=seg.get("speaker") or None,
                            )
                    except Exception as exc:
                        _record_error(store, "transcribe", f"Failed to process {audio_path.name}: {exc}")
                    finally:
                        if audio_path.exists():
                            try:
                                audio_path.unlink()
                            except OSError:
                                pass
                    if run_once and store.pending_count() == 0:
                        break
                    time.sleep(loop_interval)
                    continue
                language, text = parse_simulated_chunk(queued)
                if want_translation:
                    translated_text = translate_segment(
                        text,
                        language,
                        target_lang,
                        llm,
                        on_error=lambda ag, msg: _record_error(store, ag, msg),
                    )
            elif source == "demo":
                if demo_idx < len(demo_chunks):
                    language, text = parse_simulated_chunk(demo_chunks[demo_idx])
                    demo_idx += 1
                    if want_translation:
                        translated_text = translate_segment(
                            text,
                            language,
                            target_lang,
                            llm,
                            on_error=lambda ag, msg: _record_error(store, ag, msg),
                        )
                    if demo_idx == len(demo_chunks):
                        logger.info("[demo] Finished multilingual sample stream. Listening for UI inputs...")
                elif run_once:
                    break
            else:
                audio = capture_chunk(
                    duration_seconds=chunk_seconds,
                    sample_rate=sample_rate,
                    source=source,
                )
                result = transcribe_chunk(
                    audio,
                    translate=want_translation,
                    target_language=target_lang,
                    llm=llm,
                )
                text = result["text"]
                language = result["language"]
                translated_text = result["translated_text"]
                segment_ts = result.get("timestamp", "")
                speaker = result.get("speaker") or None
                if run_once and not text:
                    break

            if text:
                _process_segment(
                    text,
                    language,
                    translated_text,
                    prefs,
                    store,
                    llm,
                    segment_ts=locals().get("segment_ts", ""),
                    speaker=locals().get("speaker"),
                )
                if run_once and source == "demo" and demo_idx >= len(demo_chunks) and store.pending_count() == 0:
                    break

            time.sleep(loop_interval if text or source != "demo" else 1.5)
    except KeyboardInterrupt:
        logger.info("Stopping Meeting Analyzer backend.")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Meeting Analyzer backend live loop")
    parser.add_argument(
        "--mode",
        choices=["demo", "loopback", "mic", "both"],
        help="Override capture/input source",
    )
    parser.add_argument("--mock", action="store_true", help="Use deterministic offline mock LLM")
    parser.add_argument("--reset", action="store_true", help="Clear existing meeting data on startup")
    parser.add_argument("--once", action="store_true", help="Process available chunks and exit")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    run_live_loop(
        mode=args.mode,
        use_mock=args.mock,
        reset_db=args.reset,
        run_once=args.once,
    )
