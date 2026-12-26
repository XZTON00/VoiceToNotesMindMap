from __future__ import annotations

import threading
from typing import Callable, Optional


class AndroidAudioInput:
    """Microphone capture through Android's native AudioRecord (via pyjnius).

    PortAudio/sounddevice is not available on Android, so this class offers the
    small subset AudioRecorder needs: start(), stop() and a callback receiving
    16-bit mono PCM bytes. Reading happens on a dedicated daemon thread.
    """

    def __init__(self, sample_rate: int, on_data: Callable[[bytes], None], chunk_seconds: float = 0.25):
        self.sample_rate = sample_rate
        self.on_data = on_data
        self.chunk_bytes = int(sample_rate * chunk_seconds) * 2
        self._record = None
        self._thread: Optional[threading.Thread] = None
        self._running = False

    def start(self) -> None:
        from jnius import autoclass  # type: ignore

        AudioRecord = autoclass("android.media.AudioRecord")
        AudioFormat = autoclass("android.media.AudioFormat")
        AudioSource = autoclass("android.media.MediaRecorder$AudioSource")

        channel = AudioFormat.CHANNEL_IN_MONO
        encoding = AudioFormat.ENCODING_PCM_16BIT
        min_size = AudioRecord.getMinBufferSize(self.sample_rate, channel, encoding)
        if min_size <= 0:
            raise RuntimeError("This device does not support the requested recording quality.")

        self._record = AudioRecord(AudioSource.MIC, self.sample_rate, channel, encoding,
                                   max(min_size * 2, self.chunk_bytes * 2))
        if self._record.getState() != AudioRecord.STATE_INITIALIZED:
            self._record.release()
            self._record = None
            raise RuntimeError("Could not open the microphone. Check the microphone permission.")

        # A Java-side byte[] that AudioRecord.read() fills in place.
        JArray = autoclass("java.lang.reflect.Array")
        JByte = autoclass("java.lang.Byte")
        self._jbuffer = JArray.newInstance(JByte.TYPE, self.chunk_bytes)

        self._record.startRecording()
        self._running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()

    def _read_loop(self) -> None:
        while self._running and self._record is not None:
            count = self._record.read(self._jbuffer, 0, self.chunk_bytes)
            if count <= 0:
                continue
            data = bytes((b & 0xFF) for b in self._jbuffer[:count])
            self.on_data(data)

    def stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
        if self._record is not None:
            try:
                self._record.stop()
            finally:
                self._record.release()
                self._record = None

    def close(self) -> None:
        self.stop()
