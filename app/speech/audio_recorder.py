from __future__ import annotations

import enum
import os
import threading
import time
import wave
from dataclasses import dataclass
from typing import Callable, Optional

from app.utils.paths import is_android


class RecorderState(enum.Enum):
    IDLE = "idle"
    RECORDING = "recording"
    PAUSED = "paused"
    STOPPED = "stopped"


@dataclass(frozen=True)
class QualityPreset:
    name: str
    sample_rate: int


# Vosk needs 16 kHz mono PCM. Quality presets therefore only change the
# capture sample rate of the archived audio; samples are resampled to 16 kHz
# before reaching the recognizer.
QUALITY_PRESETS: dict[str, QualityPreset] = {
    "low": QualityPreset("low", 16000),
    "standard": QualityPreset("standard", 22050),
    "high": QualityPreset("high", 44100),
}

STT_SAMPLE_RATE = 16000


def _resample_int16(pcm: bytes, src_rate: int, dst_rate: int) -> bytes:
    if src_rate == dst_rate or not pcm:
        return pcm
    import numpy as np
    samples = np.frombuffer(pcm, dtype=np.int16)
    n_out = int(len(samples) * dst_rate / src_rate)
    idx = np.linspace(0, len(samples) - 1, n_out)
    return np.interp(idx, np.arange(len(samples)), samples).astype(np.int16).tobytes()


class AudioRecorder:
    """Microphone recorder with pause/resume and a live 16 kHz chunk callback."""

    def __init__(self, quality: str = "standard", device: Optional[int] = None,
                 on_chunk: Optional[Callable[[bytes], None]] = None):
        self.quality = QUALITY_PRESETS.get(quality, QUALITY_PRESETS["standard"])
        self.device = device
        self.on_chunk = on_chunk

        self._state = RecorderState.IDLE
        self._archive_frames: list[bytes] = []
        self._lock = threading.Lock()
        self._stream = None
        self._start_time: Optional[float] = None
        self._paused_accum = 0.0
        self._pause_started_at: Optional[float] = None

    @property
    def state(self) -> RecorderState:
        return self._state

    @staticmethod
    def list_input_devices() -> list[dict]:
        try:
            import sounddevice as sd
            return [{"index": i, "name": d["name"]} for i, d in enumerate(sd.query_devices())
                    if d["max_input_channels"] > 0]
        except Exception:
            return []

    def start(self) -> None:
        if self._state in (RecorderState.RECORDING, RecorderState.PAUSED):
            return
        self._archive_frames = []
        self._start_time = time.time()
        self._paused_accum = 0.0
        self._pause_started_at = None
        rate = self.quality.sample_rate

        def _handle(data: bytes) -> None:
            if self._state != RecorderState.RECORDING:
                return
            with self._lock:
                self._archive_frames.append(data)
            if self.on_chunk is not None:
                self.on_chunk(_resample_int16(data, rate, STT_SAMPLE_RATE))

        if is_android():
            from .android_audio import AndroidAudioInput

            def _on_android_data(data: bytes) -> None:
                _handle(data)

            self._stream = AndroidAudioInput(rate, _on_android_data)
        else:
            import sounddevice as sd

            def _on_desktop_data(indata, _frames, _time_info, _status) -> None:
                _handle(bytes(indata))

            self._stream = sd.RawInputStream(samplerate=rate, blocksize=int(rate * 0.25), device=self.device,
                                             dtype="int16", channels=1, callback=_on_desktop_data)
        self._stream.start()
        self._state = RecorderState.RECORDING

    def pause(self) -> None:
        if self._state == RecorderState.RECORDING:
            self._state = RecorderState.PAUSED
            self._pause_started_at = time.time()

    def resume(self) -> None:
        if self._state == RecorderState.PAUSED:
            if self._pause_started_at is not None:
                self._paused_accum += time.time() - self._pause_started_at
                self._pause_started_at = None
            self._state = RecorderState.RECORDING

    def stop(self) -> bytes:
        if self._state == RecorderState.PAUSED and self._pause_started_at is not None:
            self._paused_accum += time.time() - self._pause_started_at
            self._pause_started_at = None
        if self._stream is not None:
            self._stream.stop()
            if hasattr(self._stream, "close"):
                self._stream.close()
            self._stream = None
        self._state = RecorderState.STOPPED
        with self._lock:
            return b"".join(self._archive_frames)

    def elapsed_seconds(self) -> float:
        if self._start_time is None:
            return 0.0
        end = self._pause_started_at or time.time()
        return max(0.0, (end - self._start_time) - self._paused_accum)

    def save_wav(self, raw_pcm: bytes, output_path: str) -> str:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with wave.open(output_path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.quality.sample_rate)
            wf.writeframes(raw_pcm)
        return output_path
