"""Speech-to-text transcription agent."""

from typing import Optional


def transcribe_chunk(audio_chunk: Optional[bytes]) -> str:
    """Convert raw audio bytes into text.

    Replace this stub with faster-whisper / Whisper API logic.
    """
    if not audio_chunk:
        return ""
    return ""
