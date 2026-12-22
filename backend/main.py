"""Live selective multi-agent loop for capturing and analyzing meetings."""

import argparse
import os
from pathlib import Path
import time
from typing import Any
from dotenv import load_dotenv

from backend.agents.actions import extract_actions
from backend.agents.capture import capture_chunk
from backend.agents.facts import extract_facts
from backend.agents.reminders import extract_reminders
from backend.agents.summary import update_summary
from backend.agents.transcribe import (
    parse_simulated_chunk,
    transcribe_chunk,
    translate_segment,
)
from backend.core.llm import LLMClient
from backend.core.store import MeetingStore

load_dotenv()


def _load_demo_chunks(path: str) -> list[str]:
    transcript_file = Path(path)
    if not transcript_file.exists():
        print(f"[demo] Sample transcript not found at {transcript_file}. Waiting for UI input...")
        return []
    return [
        line.strip()
        for line in transcript_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _process_segment(
    text: str,
    language: str,
    translated_text: str,
    prefs: dict[str, Any],
    store: MeetingStore,
    llm: LLMClient,
) -> None:
    if prefs.get("enable_transcript", True):
        store.add_transcript(text, language=language, translated_text=translated_text)
        print(f"[transcript:{language}] {text}")
        if translated_text:
            print(f"[translated->{prefs.get('target_language', 'English')}] {translated_text}")

    enabled_agents = [
        name
        for name, key in (
            ("facts", "enable_facts"),
            ("actions", "enable_actions"),
            ("reminders", "enable_reminders"),
            ("summary", "enable_summary"),
        )
        if prefs.get(key, True)
    ]
    if not enabled_agents:
        return

    if not llm.is_configured():
        print(
            "[llm] Skipping enabled agents "
            f"({', '.join(enabled_agents)}): LLM_API_KEY is empty in .env."
        )
        return

    analysis_text = translated_text or text
    counts = {"facts": 0, "actions": 0, "reminders": 0, "summary": 0}

    try:
        if prefs.get("enable_facts", True):
            facts = extract_facts(analysis_text, llm)
            for fact in facts:
                store.add_fact(fact)
            counts["facts"] = len(facts)

        if prefs.get("enable_actions", True):
            actions = extract_actions(analysis_text, llm)
            for action in actions:
                store.add_action(action)
            counts["actions"] = len(actions)

        if prefs.get("enable_reminders", True):
            reminders = extract_reminders(analysis_text, llm)
            for reminder in reminders:
                store.add_reminder(reminder)
            counts["reminders"] = len(reminders)

        if prefs.get("enable_summary", True):
            previous_summary = store.get_latest_summary()
            new_summary = update_summary(previous_summary, analysis_text, llm)
            if new_summary:
                store.save_summary(new_summary)
                counts["summary"] = 1

        print(
            f"[agents:{','.join(enabled_agents)}] "
            f"+{counts['facts']} facts, +{counts['actions']} actions, "
            f"+{counts['reminders']} reminders, summary={'updated' if counts['summary'] else 'skipped'}"
        )
    except Exception as exc:
        print(f"[llm error] Failed to analyze chunk: {exc}")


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
        print("[store] Cleared previous meeting data.")

    llm = LLMClient(provider_override="mock" if use_mock else None)
    demo_chunks = _load_demo_chunks(demo_path)
    demo_idx = 0

    prefs = store.get_preferences()
    active_source = (mode or prefs.get("audio_source") or os.getenv("INPUT_MODE", "demo")).lower()
    model_label = (
        llm.api_model
        if llm.provider in ("api", "gemini")
        else (llm.ollama_model if llm.provider == "ollama" else "deterministic-mock")
    )
    print(
        f"Meeting Analyzer backend started | source={active_source} | "
        f"llm={llm.provider} ({model_label})"
    )
    if not llm.is_configured():
        print(
            "[warning] LLM_API_KEY is not set in .env. Transcripts will still stream, "
            "but AI extraction/translation waits until LLM_API_KEY is configured (or use --mock)."
        )
    print("Press Ctrl+C to stop.")

    try:
        while True:
            prefs = store.get_preferences()
            source = (mode or prefs.get("audio_source") or os.getenv("INPUT_MODE", "demo")).lower()
            want_translation = bool(prefs.get("enable_translation", True))
            target_lang = str(prefs.get("target_language", "English"))

            text = ""
            language = "unknown"
            translated_text = ""

            # 1. Prioritize user-queued / UI-submitted chunks
            queued = store.pop_pending_input()
            if queued:
                language, text = parse_simulated_chunk(queued)
                if want_translation:
                    translated_text = translate_segment(text, language, target_lang, llm)
            elif source == "demo":
                if demo_idx < len(demo_chunks):
                    language, text = parse_simulated_chunk(demo_chunks[demo_idx])
                    demo_idx += 1
                    if want_translation:
                        translated_text = translate_segment(text, language, target_lang, llm)
                    if demo_idx == len(demo_chunks):
                        print("[demo] Finished multilingual sample stream. Listening for UI inputs...")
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
                if run_once and not text:
                    break

            if text:
                _process_segment(text, language, translated_text, prefs, store, llm)
                if run_once and source == "demo" and demo_idx >= len(demo_chunks) and store.pending_count() == 0:
                    break

            time.sleep(loop_interval if text or source != "demo" else 1.5)
    except KeyboardInterrupt:
        print("\nStopping Meeting Analyzer backend.")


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
