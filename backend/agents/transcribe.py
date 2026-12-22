"""Multilingual speech-to-text transcription and translation agent."""

import os
from pathlib import Path
import re
from typing import Optional
import numpy as np

from backend.core.llm import LLMClient

_WHISPER_MODEL = None
_LANG_TAG_RE = re.compile(r"^\[([a-zA-Z-]{2,8})\]\s*(.+)$")

_LANG_NAME_TO_CODE = {
    "english": "en",
    "hindi": "hi",
    "spanish": "es",
    "french": "fr",
    "german": "de",
    "japanese": "ja",
    "tamil": "ta",
    "mandarin": "zh",
    "chinese": "zh",
}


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


def parse_simulated_chunk(raw_line: str) -> tuple[str, str]:
    """Extract optional '[lang]' prefix from simulated multilingual transcript lines."""
    match = _LANG_TAG_RE.match(raw_line.strip())
    if match:
        return (match.group(1).lower(), match.group(2).strip())
    return ("en", raw_line.strip())


def needs_translation(detected_lang: str, target_language: str) -> bool:
    target_code = _LANG_NAME_TO_CODE.get(target_language.strip().lower(), target_language.strip().lower())
    src = (detected_lang or "").strip().lower()
    if not src or src == "unknown":
        return True
    return src != target_code


def translate_segment(
    text: str,
    source_language: str,
    target_language: str,
    llm: Optional[LLMClient],
    on_error: Optional[callable] = None,
) -> str:
    if not text.strip() or not needs_translation(source_language, target_language):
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


def transcribe_chunk(
    audio_chunk: Optional[np.ndarray],
    *,
    translate: bool = False,
    target_language: str = "English",
    llm: Optional[LLMClient] = None,
) -> dict[str, str]:
    """Transcribe an audio chunk with faster-whisper (auto language detection + VAD)."""
    if audio_chunk is None or len(audio_chunk) == 0:
        return {"text": "", "language": "unknown", "translated_text": ""}

    model = _get_whisper_model()
    segments, info = model.transcribe(audio_chunk, language=None, vad_filter=True)
    text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
    detected_lang = getattr(info, "language", "unknown") or "unknown"

    if not text:
        return {"text": "", "language": detected_lang, "translated_text": ""}

    translated_text = ""
    if translate and needs_translation(detected_lang, target_language):
        if target_language.strip().lower() == "english" and (llm is None or not llm.is_configured()):
            tr_segments, _ = model.transcribe(
                audio_chunk, task="translate", language=detected_lang, vad_filter=True
            )
            translated_text = " ".join(s.text.strip() for s in tr_segments if s.text.strip()).strip()
        else:
            translated_text = translate_segment(text, detected_lang, target_language, llm)

    return {
        "text": text,
        "language": detected_lang,
        "translated_text": translated_text,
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


def transcribe_audio_file(
    file_path: str | Path,
    *,
    translate: bool = False,
    target_language: str = "English",
    llm: Optional[LLMClient] = None,
    on_error: Optional[callable] = None,
) -> list[dict[str, str]]:
    """Transcribe a .wav or .mp3 file segment-by-segment using faster-whisper."""
    target = Path(file_path)
    if not target.exists():
        raise FileNotFoundError(f"Audio file not found: {target}")

    audio_array = load_audio_file(target, sample_rate=16000)
    if len(audio_array) == 0:
        return []

    model = _get_whisper_model()
    segments, info = model.transcribe(audio_array, language=None, vad_filter=True)
    detected_lang = getattr(info, "language", "unknown") or "unknown"

    results: list[dict[str, str]] = []
    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        translated_text = ""
        if translate and needs_translation(detected_lang, target_language):
            translated_text = translate_segment(
                text,
                detected_lang,
                target_language,
                llm,
                on_error=on_error,
            )
        results.append(
            {
                "text": text,
                "language": detected_lang,
                "translated_text": translated_text,
            }
        )
    return results
