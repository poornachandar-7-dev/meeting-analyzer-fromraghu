"""Agent 1: Multilingual speech-to-text transcription and translation agent."""

import os
from pathlib import Path
import re
from typing import Optional
import numpy as np
from pydantic import BaseModel

from backend.core.llm import LLMClient

_WHISPER_MODEL = None
_LANG_TAG_RE = re.compile(r"^\[([a-zA-Z-]{2,8})\]\s*(.+)$")
_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")
_LATIN_RE = re.compile(r"[A-Za-z]")

_LANG_NAME_TO_CODE = {
    "english": "en",
    "telugu": "te",
    "hindi": "hi",
    "spanish": "es",
    "french": "fr",
    "german": "de",
    "japanese": "ja",
    "tamil": "ta",
    "mandarin": "zh",
    "chinese": "zh",
}

_CODE_TO_LANG_NAME = {
    "en": "English",
    "te": "Telugu",
    "hi": "Hindi",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "ja": "Japanese",
    "ta": "Tamil",
    "zh": "Mandarin",
    "mixed": "Mixed",
    "unknown": "Unknown",
}


class TranscriptSegment(BaseModel):
    timestamp: str          # e.g., "00:00–00:05"
    language: str           # e.g., "English", "Telugu", "Mixed"
    transcription: str      # Verbatim original text
    translation: Optional[str] = None
    speaker: Optional[str] = None


def _get_whisper_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        from faster_whisper import WhisperModel

        model_size = os.getenv("WHISPER_MODEL", "small")
        device = os.getenv("WHISPER_DEVICE", "cpu")
        compute_type = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
        print(f"[transcribe] Loading faster-whisper '{model_size}' ({device}/{compute_type})...")
        try:
            _WHISPER_MODEL = WhisperModel(
                model_size, device=device, compute_type=compute_type, local_files_only=True
            )
        except Exception:
            _WHISPER_MODEL = WhisperModel(model_size, device=device, compute_type=compute_type)
    return _WHISPER_MODEL


def format_mm_ss(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    mins, secs = divmod(total, 60)
    return f"{mins:02d}:{secs:02d}"


def format_timestamp_range(start_sec: float, end_sec: float) -> str:
    return f"{format_mm_ss(start_sec)}–{format_mm_ss(max(start_sec, end_sec))}"


def normalize_language_label(lang_code: str, text: str = "") -> str:
    has_telugu = bool(_TELUGU_RE.search(text))
    has_latin = bool(_LATIN_RE.search(text))
    if has_telugu and has_latin:
        return "Mixed"
    code = (lang_code or "unknown").strip().lower()
    if code in _CODE_TO_LANG_NAME:
        return _CODE_TO_LANG_NAME[code]
    return code.capitalize() if code else "Unknown"


def parse_simulated_chunk(raw_line: str) -> tuple[str, str]:
    """Extract optional '[lang]' prefix from simulated multilingual transcript lines."""
    match = _LANG_TAG_RE.match(raw_line.strip())
    if match:
        return (normalize_language_label(match.group(1), match.group(2)), match.group(2).strip())
    return (normalize_language_label("en", raw_line), raw_line.strip())


def needs_translation(detected_lang: str, target_language: str) -> bool:
    src_norm = (detected_lang or "").strip().lower()
    tgt_norm = target_language.strip().lower()
    if src_norm == "mixed":
        return True
    src_code = _LANG_NAME_TO_CODE.get(src_norm, src_norm)
    tgt_code = _LANG_NAME_TO_CODE.get(tgt_norm, tgt_norm)
    if not src_code or src_code == "unknown":
        return True
    return src_code != tgt_code


def translate_segment(
    text: str,
    source_language: str,
    target_language: str,
    llm: Optional[LLMClient],
    on_error: Optional[callable] = None,
) -> str:
    if not text.strip() or text.strip() in ("[inaudible]", "[unclear]"):
        return ""
    if not needs_translation(source_language, target_language):
        return ""
    if llm is None or not llm.is_configured():
        return ""
    try:
        translated = llm.translate(
            text,
            target_language=target_language,
            source_language=source_language or "auto",
        )
        if translated.strip() == text.strip():
            return ""
        return translated
    except Exception as exc:
        msg = f"Translation failed ({source_language}->{target_language}): {exc}"
        print(f"[translate error] {msg}")
        if on_error:
            on_error("translate", msg)
        return ""


def _segment_text_or_marker(seg) -> Optional[str]:
    text = (getattr(seg, "text", "") or "").strip()
    avg_logprob = getattr(seg, "avg_logprob", 0.0)
    no_speech_prob = getattr(seg, "no_speech_prob", 0.0)
    if not text:
        if no_speech_prob < 0.7:
            return "[inaudible]"
        return None
    if avg_logprob < -1.35 and no_speech_prob > 0.75:
        return "[unclear]"
    return text


def transcribe_chunk(
    audio_chunk: Optional[np.ndarray],
    *,
    translate: bool = False,
    target_language: str = "English",
    llm: Optional[LLMClient] = None,
    speaker: Optional[str] = None,
    offset_seconds: float = 0.0,
) -> dict[str, str]:
    """Transcribe a live NumPy audio chunk with faster-whisper (auto-detect + VAD)."""
    if audio_chunk is None or len(audio_chunk) == 0:
        return {"text": "", "language": "Unknown", "translated_text": "", "timestamp": "00:00–00:00"}

    model = _get_whisper_model()
    segments, info = model.transcribe(audio_chunk, language=None, vad_filter=True)
    seg_list = list(segments)
    parts = [t for s in seg_list if (t := _segment_text_or_marker(s))]
    text = " ".join(parts).strip()
    raw_lang = getattr(info, "language", "unknown") or "unknown"
    lang_label = normalize_language_label(raw_lang, text)

    if seg_list:
        ts_range = format_timestamp_range(
            offset_seconds + float(getattr(seg_list[0], "start", 0.0)),
            offset_seconds + float(getattr(seg_list[-1], "end", len(audio_chunk) / 16000.0)),
        )
    else:
        ts_range = format_timestamp_range(offset_seconds, offset_seconds + len(audio_chunk) / 16000.0)

    if not text:
        return {"text": "", "language": lang_label, "translated_text": "", "timestamp": ts_range}

    translated_text = ""
    if translate and needs_translation(lang_label, target_language):
        if target_language.strip().lower() == "english" and (llm is None or not llm.is_configured()):
            tr_segments, _ = model.transcribe(
                audio_chunk, task="translate", language=raw_lang, vad_filter=True
            )
            translated_text = " ".join(s.text.strip() for s in tr_segments if s.text.strip()).strip()
        else:
            translated_text = translate_segment(text, lang_label, target_language, llm)

    if speaker and text not in ("[inaudible]", "[unclear]"):
        text = f"{speaker}: {text}"

    return {
        "text": text,
        "language": lang_label,
        "translated_text": translated_text,
        "timestamp": ts_range,
        "speaker": speaker or "",
    }


def load_audio_file(file_path: str | Path, sample_rate: int = 16000) -> np.ndarray:
    """Decode .wav or .mp3 audio into a 16kHz mono float32 NumPy array via PyAV."""
    import av

    resampler = av.AudioResampler(format="flt", layout="mono", rate=sample_rate)
    chunks: list[np.ndarray] = []
    with av.open(str(file_path), mode="r") as container:
        for frame in container.decode(audio=0):
            for out_frame in resampler.resample(frame):
                chunks.append(out_frame.to_ndarray().reshape(-1))
        for out_frame in resampler.resample(None):
            chunks.append(out_frame.to_ndarray().reshape(-1))
    if not chunks:
        return np.array([], dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32, copy=False)


def transcribe_audio_segments(
    file_path: str | Path,
    *,
    translate: bool = False,
    target_language: str = "English",
    llm: Optional[LLMClient] = None,
    on_error: Optional[callable] = None,
) -> list[TranscriptSegment]:
    """Transcribe a .wav or .mp3 file into chronological TranscriptSegment models."""
    target = Path(file_path)
    if not target.exists():
        raise FileNotFoundError(f"Audio file not found: {target}")

    audio_array = load_audio_file(target, sample_rate=16000)
    if len(audio_array) == 0:
        return []

    model = _get_whisper_model()
    segments, info = model.transcribe(audio_array, language=None, vad_filter=True)
    raw_lang = getattr(info, "language", "unknown") or "unknown"

    results: list[TranscriptSegment] = []
    for seg in segments:
        text = _segment_text_or_marker(seg)
        if not text:
            continue
        ts_range = format_timestamp_range(float(seg.start), float(seg.end))
        lang_label = normalize_language_label(raw_lang, text)
        translated_text: Optional[str] = None
        if translate and needs_translation(lang_label, target_language):
            tr = translate_segment(
                text,
                lang_label,
                target_language,
                llm,
                on_error=on_error,
            )
            translated_text = tr or None

        results.append(
            TranscriptSegment(
                timestamp=ts_range,
                language=lang_label,
                transcription=text,
                translation=translated_text,
                speaker=None,
            )
        )
    return results


def transcribe_audio_file(
    file_path: str | Path,
    *,
    translate: bool = False,
    target_language: str = "English",
    llm: Optional[LLMClient] = None,
    on_error: Optional[callable] = None,
) -> list[dict[str, str]]:
    """Backwards-compatible dict wrapper returning TranscriptSegment payloads."""
    models = transcribe_audio_segments(
        file_path,
        translate=translate,
        target_language=target_language,
        llm=llm,
        on_error=on_error,
    )
    return [
        {
            "timestamp": m.timestamp,
            "text": m.transcription,
            "language": m.language,
            "translated_text": m.translation or "",
            "speaker": m.speaker or "",
        }
        for m in models
    ]
