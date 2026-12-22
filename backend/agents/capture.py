"""Parallel audio capture agent using soundcard (system loopback + optional mic)."""

from concurrent.futures import ThreadPoolExecutor
from typing import Optional
import numpy as np


def _record_from_device(mic, duration_seconds: float, sample_rate: int) -> Optional[np.ndarray]:
    num_frames = int(duration_seconds * sample_rate)
    if num_frames <= 0:
        return None
    with mic.recorder(samplerate=sample_rate, channels=1) as rec:
        data = rec.record(numframes=num_frames)
    mono = np.asarray(data, dtype=np.float32).reshape(-1)
    return mono


def capture_chunk(
    duration_seconds: float = 4.0,
    sample_rate: int = 16000,
    source: str = "loopback",
) -> Optional[np.ndarray]:
    """Capture a rolling audio chunk from system loopback, mic, or both in parallel."""
    try:
        import soundcard as sc
    except Exception as exc:
        print(f"[capture] soundcard unavailable: {exc}")
        return None

    mode = source.lower()
    loopback_mic = None
    input_mic = None

    try:
        if mode in ("loopback", "both"):
            speaker = sc.default_speaker()
            if speaker is not None:
                loopback_mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
        if mode in ("mic", "both"):
            input_mic = sc.default_microphone()
    except Exception as exc:
        print(f"[capture] Audio device lookup failed ({mode}): {exc}")
        return None

    chunks: list[np.ndarray] = []
    try:
        if mode == "both" and loopback_mic is not None and input_mic is not None:
            with ThreadPoolExecutor(max_workers=2) as pool:
                f_lb = pool.submit(_record_from_device, loopback_mic, duration_seconds, sample_rate)
                f_mic = pool.submit(_record_from_device, input_mic, duration_seconds, sample_rate)
                lb_data = f_lb.result()
                mic_data = f_mic.result()
            if lb_data is not None and mic_data is not None:
                n = min(len(lb_data), len(mic_data))
                mixed = np.clip(0.7 * lb_data[:n] + 0.7 * mic_data[:n], -1.0, 1.0)
                chunks.append(mixed)
            elif lb_data is not None:
                chunks.append(lb_data)
            elif mic_data is not None:
                chunks.append(mic_data)
        else:
            target = loopback_mic if mode == "loopback" else input_mic
            if target is None:
                return None
            rec = _record_from_device(target, duration_seconds, sample_rate)
            if rec is not None:
                chunks.append(rec)
    except Exception as exc:
        print(f"[capture] Recording error ({mode}): {exc}")
        return None

    if not chunks:
        return None
    audio = chunks[0]
    if float(np.max(np.abs(audio))) < 1e-4:
        return None
    return audio
