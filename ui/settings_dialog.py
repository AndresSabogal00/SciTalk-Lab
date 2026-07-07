"""Settings: Ollama URL + model, Whisper model size. Persisted in SQLite."""

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)

from core.llm_client import OllamaClient

WHISPER_SIZES = ["tiny", "base", "small", "medium"]


class SettingsDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Settings")
        self.setMinimumWidth(420)

        lay = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(12)

        self.url_edit = QLineEdit(db.get_setting("ollama_url"))
        form.addRow("Ollama URL", self.url_edit)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        current_model = db.get_setting("ollama_model")
        installed = []
        try:
            installed = OllamaClient(db.get_setting("ollama_url")).list_models()
        except Exception:
            pass
        for name in installed:
            self.model_combo.addItem(name)
        self.model_combo.setCurrentText(current_model)
        form.addRow("LLM model", self.model_combo)

        self.whisper_combo = QComboBox()
        self.whisper_combo.addItems(WHISPER_SIZES)
        current_whisper = db.get_setting("whisper_model")
        if current_whisper in WHISPER_SIZES:
            self.whisper_combo.setCurrentText(current_whisper)
        form.addRow("Whisper model", self.whisper_combo)

        lay.addLayout(form)

        hint = QLabel(
            "Models must be installed in Ollama first (e.g. `ollama pull llama3.2`). "
            "Larger Whisper models transcribe better but slower; changes take effect "
            "on the next session."
        )
        hint.setWordWrap(True)
        hint.setProperty("secondary", True)
        lay.addWidget(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def _save(self):
        self.db.set_setting("ollama_url", self.url_edit.text().strip() or "http://localhost:11434")
        self.db.set_setting("ollama_model", self.model_combo.currentText().strip() or "llama3.2")
        self.db.set_setting("whisper_model", self.whisper_combo.currentText())
        self.accept()
