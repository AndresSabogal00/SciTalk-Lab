#!/usr/bin/env python3
"""SciTalk Lab — practice spoken scientific English with a local LLM.

Everything runs on-device: Ollama for the conversation partner and feedback,
faster-whisper for speech-to-text, SQLite for persistence.
"""

import sys

if sys.version_info < (3, 10):
    sys.exit(
        "SciTalk Lab requiere Python 3.10 o superior "
        f"(tienes {sys.version_info.major}.{sys.version_info.minor}). "
        "Instrucciones de instalación en el README."
    )

from PyQt6.QtWidgets import QApplication

from db.database import Database
from ui.main_window import MainWindow
from ui.theme import apply_theme


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("SciTalk Lab")
    apply_theme(app)

    db = Database()
    window = MainWindow(db)
    window.show()

    code = app.exec()
    db.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
