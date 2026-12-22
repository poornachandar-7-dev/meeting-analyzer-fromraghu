"""Audio capture agent."""

from typing import Optional


def capture_chunk(duration_seconds: int = 10) -> Optional[bytes]:
    """Record an audio chunk from the active input device.

    Replace this stub with sounddevice / pyaudio recording logic.
    """
    _ = duration_seconds
    return None
