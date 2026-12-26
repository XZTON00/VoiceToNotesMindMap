"""Minimal ctypes binding for Vosk's C API (vosk_api.h).

Why: the `vosk` pip package ships no Android build. On Android we bundle the
official prebuilt `libvosk.so` (from the vosk-android release) and talk to it
directly. On desktop, `load_vosk()` simply returns the regular `vosk` package.
Exposes the same names the app uses: Model, KaldiRecognizer, SetLogLevel.
"""
from __future__ import annotations

import ctypes
import os
from types import SimpleNamespace
from typing import Optional


def _load_library() -> ctypes.CDLL:
    candidates = ["libvosk.so"]
    env_dir = os.environ.get("VOSK_LIB_DIR")
    if env_dir:
        candidates.insert(0, os.path.join(env_dir, "libvosk.so"))
    last_error: Optional[Exception] = None
    for name in candidates:
        try:
            return ctypes.CDLL(name)
        except OSError as exc:
            last_error = exc
    raise RuntimeError(f"libvosk.so could not be loaded: {last_error}")


def _build_binding() -> SimpleNamespace:
    lib = _load_library()
    vp, cp = ctypes.c_void_p, ctypes.c_char_p

    lib.vosk_model_new.argtypes, lib.vosk_model_new.restype = [cp], vp
    lib.vosk_model_free.argtypes = [vp]
    lib.vosk_recognizer_new.argtypes, lib.vosk_recognizer_new.restype = [vp, ctypes.c_float], vp
    lib.vosk_recognizer_set_words.argtypes = [vp, ctypes.c_int]
    lib.vosk_recognizer_accept_waveform.argtypes = [vp, cp, ctypes.c_int]
    lib.vosk_recognizer_accept_waveform.restype = ctypes.c_int
    for fn in ("vosk_recognizer_result", "vosk_recognizer_partial_result", "vosk_recognizer_final_result"):
        getattr(lib, fn).argtypes, getattr(lib, fn).restype = [vp], cp
    lib.vosk_recognizer_free.argtypes = [vp]
    lib.vosk_set_log_level.argtypes = [ctypes.c_int]

    class Model:
        def __init__(self, path: str):
            self._handle = lib.vosk_model_new(path.encode("utf-8"))
            if not self._handle:
                raise RuntimeError(f"Failed to load Vosk model at {path}")

        def __del__(self):
            handle = getattr(self, "_handle", None)
            if handle:
                lib.vosk_model_free(handle)
                self._handle = None

    class KaldiRecognizer:
        def __init__(self, model: Model, sample_rate: float):
            self._model = model  # keep alive for the recognizer's lifetime
            self._handle = lib.vosk_recognizer_new(model._handle, float(sample_rate))
            if not self._handle:
                raise RuntimeError("Failed to create Vosk recognizer")

        def SetWords(self, enable: bool) -> None:
            lib.vosk_recognizer_set_words(self._handle, 1 if enable else 0)

        def AcceptWaveform(self, data: bytes) -> bool:
            return lib.vosk_recognizer_accept_waveform(self._handle, data, len(data)) > 0

        def Result(self) -> str:
            return lib.vosk_recognizer_result(self._handle).decode("utf-8")

        def PartialResult(self) -> str:
            return lib.vosk_recognizer_partial_result(self._handle).decode("utf-8")

        def FinalResult(self) -> str:
            return lib.vosk_recognizer_final_result(self._handle).decode("utf-8")

        def __del__(self):
            handle = getattr(self, "_handle", None)
            if handle:
                lib.vosk_recognizer_free(handle)
                self._handle = None

    return SimpleNamespace(Model=Model, KaldiRecognizer=KaldiRecognizer,
                           SetLogLevel=lambda level: lib.vosk_set_log_level(level))


def load_vosk():
    """Return an object exposing Model, KaldiRecognizer and SetLogLevel."""
    try:
        import vosk  # desktop / development
        return vosk
    except ImportError:
        return _build_binding()
