"""Main window: sidebar navigation + stacked pages + Ollama status pill."""

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.llm_client import OllamaClient
from core.ollama_boot import try_start_server
from core.transcriber import Transcriber
from ui import theme
from ui.help_texts import STARTUP_HELP
from ui.practice import PracticeView
from ui.progress import ProgressView
from ui.settings_dialog import SettingsDialog
from ui.vocabulary import VocabularyView
from ui.workers import OllamaStatusWorker

NAV = [("🗣  Practice", 0), ("📇  Vocabulary", 1), ("📈  Progress", 2)]


class MainWindow(QMainWindow):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.client = self._make_client()
        self.transcriber = Transcriber(db.get_setting("whisper_model"))
        self._status_worker = None

        self.setWindowTitle("SciTalk Lab")
        self.resize(1120, 780)
        self.setMinimumSize(940, 640)
        self._build()

        # First status check shortly after the window paints; then every 30 s.
        QTimer.singleShot(400, self._first_check)
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._check_status)
        self._status_timer.start(30_000)

    def _make_client(self) -> OllamaClient:
        return OllamaClient(
            self.db.get_setting("ollama_url"), self.db.get_setting("ollama_model")
        )

    # ------------------------------------------------------------------ ui

    def _build(self):
        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Sidebar
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(210)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 20, 14, 16)
        side.setSpacing(6)

        logo = QLabel("🧪 SciTalk Lab")
        logo.setStyleSheet("font-size: 17px; font-weight: 800;")
        side.addWidget(logo)
        tagline = QLabel("Scientific English,\nout loud.")
        tagline.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: 11px;")
        side.addWidget(tagline)
        side.addSpacing(18)

        self.nav_group = QButtonGroup(self)
        for label, idx in NAV:
            btn = QPushButton(label)
            btn.setProperty("nav", True)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.nav_group.addButton(btn, idx)
            side.addWidget(btn)
            if idx == 0:
                btn.setChecked(True)
        self.nav_group.idClicked.connect(self._switch_page)

        side.addStretch()

        self.status_pill = QLabel("●  checking…")
        self.status_pill.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 12px; padding: 4px;"
        )
        self.status_pill.setToolTip("Ollama connection status")
        side.addWidget(self.status_pill)

        settings_btn = QPushButton("⚙  Settings")
        settings_btn.setProperty("nav", True)
        settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_btn.clicked.connect(self._open_settings)
        side.addWidget(settings_btn)

        layout.addWidget(sidebar)

        # Pages
        self.pages = QStackedWidget()
        self.practice = PracticeView(
            self.db, lambda: self.client, lambda: self.transcriber
        )
        self.vocabulary = VocabularyView(self.db)
        self.progress = ProgressView(self.db)
        for page in (self.practice, self.vocabulary, self.progress):
            self.pages.addWidget(page)
        layout.addWidget(self.pages, stretch=1)

        self.setCentralWidget(root)
        self.practice.refresh()

    def _switch_page(self, idx: int):
        self.pages.setCurrentIndex(idx)
        page = self.pages.currentWidget()
        if hasattr(page, "refresh"):
            page.refresh()

    def _open_settings(self):
        dialog = SettingsDialog(self.db, self)
        if dialog.exec():
            self.client = self._make_client()
            new_size = self.db.get_setting("whisper_model")
            if new_size != self.transcriber.model_size:
                self.transcriber = Transcriber(new_size)
            self._check_status()

    # -------------------------------------------------------------- status

    def _first_check(self):
        if self.client.is_running():
            self._check_status()
            return
        # Try to boot the server ourselves before bothering the user.
        if try_start_server():
            self.status_pill.setText("●  starting Ollama…")
            self.status_pill.setStyleSheet(
                f"color: {theme.WARNING}; font-size: 12px; padding: 4px;"
            )
            QTimer.singleShot(3500, self._first_check_retry)
        else:
            QMessageBox.warning(self, "Ollama is not running", STARTUP_HELP)
            self._check_status()

    def _first_check_retry(self):
        if not self.client.is_running():
            QMessageBox.warning(self, "Ollama is not running", STARTUP_HELP)
        self._check_status()

    def _check_status(self):
        if self._status_worker and self._status_worker.isRunning():
            return
        self._status_worker = OllamaStatusWorker(self.client, self)
        self._status_worker.status.connect(self._on_status)
        self._status_worker.start()

    def _on_status(self, running: bool, model: bool):
        if running and model:
            self.status_pill.setText(f"●  Ollama · {self.client.model}")
            self.status_pill.setStyleSheet(
                f"color: {theme.SUCCESS}; font-size: 12px; padding: 4px;"
            )
            self.status_pill.setToolTip("Ollama connected, model available")
        elif running:
            self.status_pill.setText(f"●  model “{self.client.model}” missing")
            self.status_pill.setStyleSheet(
                f"color: {theme.WARNING}; font-size: 12px; padding: 4px;"
            )
            self.status_pill.setToolTip(f"Run: ollama pull {self.client.model}")
        else:
            self.status_pill.setText("●  Ollama offline")
            self.status_pill.setStyleSheet(
                f"color: {theme.DANGER}; font-size: 12px; padding: 4px;"
            )
            self.status_pill.setToolTip("Run: ollama serve")
