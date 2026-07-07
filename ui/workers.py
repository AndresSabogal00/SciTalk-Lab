"""QThread workers: everything slow (LLM, Whisper, network) runs here so the
UI thread never blocks. Owners must keep a reference to a running worker."""

from PyQt6.QtCore import QThread, pyqtSignal

from core.llm_client import OllamaModelMissing, OllamaNotRunning


class ChatWorker(QThread):
    """Streams one assistant reply for the given message history."""

    chunk = pyqtSignal(str)
    finished_ok = pyqtSignal(str)
    failed = pyqtSignal(str, str)  # kind, detail

    def __init__(self, client, messages, parent=None):
        super().__init__(parent)
        self.client = client
        self.messages = messages

    def run(self):
        try:
            reply = self.client.chat(self.messages, on_chunk=self.chunk.emit)
            self.finished_ok.emit(reply)
        except OllamaNotRunning as e:
            self.failed.emit("not_running", str(e))
        except OllamaModelMissing as e:
            self.failed.emit("model_missing", str(e))
        except Exception as e:  # noqa: BLE001 - surfaced to the user
            self.failed.emit("error", str(e))


class FeedbackWorker(QThread):
    """Runs the rubric evaluation over a finished transcript."""

    done = pyqtSignal(object, str)  # (dict | None, raw_text)
    failed = pyqtSignal(str, str)

    def __init__(self, client, transcript, discipline, scenario, parent=None):
        super().__init__(parent)
        self.client = client
        self.transcript = transcript
        self.discipline = discipline
        self.scenario = scenario

    def run(self):
        try:
            parsed, raw = self.client.evaluate_session(
                self.transcript, self.discipline, self.scenario
            )
            self.done.emit(parsed, raw)
        except OllamaNotRunning as e:
            self.failed.emit("not_running", str(e))
        except OllamaModelMissing as e:
            self.failed.emit("model_missing", str(e))
        except Exception as e:  # noqa: BLE001
            self.failed.emit("error", str(e))


class TranscribeWorker(QThread):
    """Transcribes one recorded utterance (loads Whisper on first use)."""

    done = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, transcriber, audio, parent=None):
        super().__init__(parent)
        self.transcriber = transcriber
        self.audio = audio

    def run(self):
        try:
            self.done.emit(self.transcriber.transcribe(self.audio))
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class WhisperWarmupWorker(QThread):
    """Preloads the Whisper model so the first push-to-talk is fast."""

    done = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, transcriber, parent=None):
        super().__init__(parent)
        self.transcriber = transcriber

    def run(self):
        try:
            self.transcriber.ensure_loaded()
            self.done.emit()
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class OllamaStatusWorker(QThread):
    """Checks server reachability and model presence for the status pill."""

    status = pyqtSignal(bool, bool)  # server_running, model_present

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client

    def run(self):
        running = self.client.is_running()
        model = False
        if running:
            try:
                model = self.client.has_model()
            except Exception:  # noqa: BLE001
                model = False
        self.status.emit(running, model)
