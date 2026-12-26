from __future__ import annotations

import json
import threading
from typing import Callable, Optional

from .model_manager import ModelManager
from .vosk_binding import load_vosk

# Loading a Vosk model is the expensive step; cache it across recognizers.
_MODEL_CACHE: dict[str, object] = {}
_MODEL_CACHE_LOCK = threading.Lock()


class OfflineTranscriber:
    """Streaming offline speech recognition on top of Vosk."""

    def __init__(self, model_manager: ModelManager, language: str = "en-us", sample_rate: int = 16000,
                 on_partial: Optional[Callable[[str], None]] = None,
                 on_final: Optional[Callable[[str], None]] = None):
        self.model_manager = model_manager
        self.language = language
        self.sample_rate = sample_rate
        self.on_partial = on_partial
        self.on_final = on_final
        self._recognizer = None
        self._final_segments: list[str] = []
        self._lock = threading.Lock()

    def load(self) -> None:
        vosk = load_vosk()

        model_path = self.model_manager.ensure_model(self.language)
        with _MODEL_CACHE_LOCK:
            model = _MODEL_CACHE.get(model_path)
            if model is None:
                vosk.SetLogLevel(-1)
                model = vosk.Model(model_path)
                _MODEL_CACHE[model_path] = model
        self._recognizer = vosk.KaldiRecognizer(model, self.sample_rate)
        self._recognizer.SetWords(True)

    def feed(self, pcm_chunk: bytes) -> None:
        if self._recognizer is None:
            raise RuntimeError("Transcriber not loaded. Call load() first.")
        if self._recognizer.AcceptWaveform(pcm_chunk):
            text = json.loads(self._recognizer.Result()).get("text", "").strip()
            if text:
                with self._lock:
                    self._final_segments.append(text)
                if self.on_final is not None:
                    self.on_final(text)
        else:
            text = json.loads(self._recognizer.PartialResult()).get("partial", "").strip()
            if text and self.on_partial is not None:
                self.on_partial(text)

    def finish(self) -> str:
        if self._recognizer is not None:
            text = json.loads(self._recognizer.FinalResult()).get("text", "").strip()
            if text:
                with self._lock:
                    self._final_segments.append(text)
                if self.on_final is not None:
                    self.on_final(text)
        with self._lock:
            full = " ".join(self._final_segments)
            self._final_segments = []
        return full
