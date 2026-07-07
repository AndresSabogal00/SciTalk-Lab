"""Microphone capture (sounddevice) and local transcription (faster-whisper).

Both are used from QThread workers; nothing here touches the UI. The Whisper
model is lazy-loaded on first use because the first load downloads ~460 MB.
"""

import threading

import numpy as np

SAMPLE_RATE = 16000

try:
    import sounddevice as sd
    _SD_ERROR = None
except OSError as e:  # PortAudio missing/broken
    sd = None
    _SD_ERROR = str(e)


class MicrophoneError(Exception):
    pass


def has_input_device() -> bool:
    if sd is None:
        return False
    try:
        return any(d["max_input_channels"] > 0 for d in sd.query_devices())
    except Exception:
        return False


class Recorder:
    """Push-to-talk recorder: start() opens the stream, stop() returns audio."""

    def __init__(self):
        self._stream = None
        self._chunks: list[np.ndarray] = []
        self._lock = threading.Lock()

    @property
    def recording(self) -> bool:
        return self._stream is not None

    def start(self):
        if sd is None:
            raise MicrophoneError(f"Audio backend unavailable: {_SD_ERROR}")
        if self._stream is not None:
            return
        self._chunks = []

        def callback(indata, frames, time_info, status):
            with self._lock:
                self._chunks.append(indata.copy())

        try:
            self._stream = sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="float32",
                callback=callback,
            )
            self._stream.start()
        except Exception as e:
            self._stream = None
            raise MicrophoneError(
                f"Could not open the microphone: {e}. "
                "Check System Settings > Privacy & Security > Microphone."
            ) from e

    def stop(self) -> np.ndarray:
        """Stop recording and return mono float32 audio at 16 kHz."""
        if self._stream is None:
            return np.zeros(0, dtype=np.float32)
        try:
            self._stream.stop()
            self._stream.close()
        finally:
            self._stream = None
        with self._lock:
            if not self._chunks:
                return np.zeros(0, dtype=np.float32)
            audio = np.concatenate(self._chunks, axis=0)
            self._chunks = []
        return audio.flatten().astype(np.float32)


class Transcriber:
    """Lazy-loading wrapper around faster-whisper."""

    def __init__(self, model_size: str = "small"):
        self.model_size = model_size
        self._model = None
        self._load_lock = threading.Lock()

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def ensure_loaded(self):
        """Load the Whisper model (downloads it on first ever use). Blocking."""
        with self._load_lock:
            if self._model is None:
                from faster_whisper import WhisperModel

                # CTranslate2 has no Metal backend; int8 on CPU is fast enough
                # for short push-to-talk utterances on Apple Silicon.
                self._model = WhisperModel(
                    self.model_size, device="cpu", compute_type="int8"
                )

    def transcribe(self, audio: np.ndarray) -> str:
        """Transcribe 16 kHz mono float32 audio to English text."""
        if audio.size < SAMPLE_RATE // 4:  # under ~0.25 s: nothing useful
            return ""
        self.ensure_loaded()
        segments, _info = self._model.transcribe(
            audio,
            language="en",
            beam_size=1,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
