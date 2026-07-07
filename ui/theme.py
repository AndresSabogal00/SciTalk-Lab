"""Dark, Apple-flavored theme: palette constants + global QSS."""

from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication

# Base surfaces
BG = "#1c1c1e"
SIDEBAR = "#161618"
CARD = "#2c2c2e"
CARD_HOVER = "#3a3a3c"
BORDER = "#3a3a3c"

# Ink
TEXT = "#f2f2f7"
TEXT_SECONDARY = "#98989d"
TEXT_MUTED = "#6e6e73"

# Accents / status
ACCENT = "#0a84ff"
ACCENT_HOVER = "#2a94ff"
DANGER = "#ff453a"
WARNING = "#ffd60a"
SUCCESS = "#30d158"

# Chart series (validated for CVD + contrast on BG, dark mode)
CHART_SERIES = {
    "technical_vocabulary": "#3987e5",
    "clarity": "#199e70",
    "register": "#c98500",
}
CHART_GRID = "#2c2c2a"
CHART_AXIS = "#898781"


def score_color(score: int | None) -> str:
    if score is None:
        return TEXT_MUTED
    if score <= 3:
        return DANGER
    if score <= 6:
        return WARNING
    return SUCCESS


QSS = f"""
QMainWindow, QDialog {{
    background-color: {BG};
}}
QWidget {{
    color: {TEXT};
    font-size: 13px;
}}
QLabel {{
    background: transparent;
}}
QLabel[secondary="true"] {{
    color: {TEXT_SECONDARY};
}}
QLabel[title="true"] {{
    font-size: 22px;
    font-weight: 700;
}}
QLabel[subtitle="true"] {{
    font-size: 14px;
    color: {TEXT_SECONDARY};
}}

/* ---------- sidebar ---------- */
QWidget#sidebar {{
    background-color: {SIDEBAR};
    border-right: 1px solid {CARD};
}}
QPushButton[nav="true"] {{
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 9px 12px;
    text-align: left;
    font-size: 14px;
    color: {TEXT_SECONDARY};
}}
QPushButton[nav="true"]:hover {{
    background-color: {CARD};
    color: {TEXT};
}}
QPushButton[nav="true"]:checked {{
    background-color: {CARD};
    color: {TEXT};
    font-weight: 600;
}}

/* ---------- buttons ---------- */
QPushButton {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 14px;
}}
QPushButton:hover {{
    background-color: {CARD_HOVER};
}}
QPushButton:disabled {{
    color: {TEXT_MUTED};
}}
QPushButton[accent="true"] {{
    background-color: {ACCENT};
    border: none;
    color: white;
    font-weight: 600;
}}
QPushButton[accent="true"]:hover {{
    background-color: {ACCENT_HOVER};
}}
QPushButton[accent="true"]:disabled {{
    background-color: #1e3a5c;
    color: #8ea9c4;
}}
QPushButton[danger="true"] {{
    background-color: transparent;
    border: 1px solid {DANGER};
    color: {DANGER};
}}
QPushButton[danger="true"]:hover {{
    background-color: rgba(255, 69, 58, 0.12);
}}

/* ---------- inputs ---------- */
QLineEdit, QTextEdit, QPlainTextEdit {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 8px 10px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QTextEdit:focus {{
    border: 1px solid {ACCENT};
}}
QComboBox {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 10px;
}}
QComboBox:hover {{
    background-color: {CARD_HOVER};
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    selection-background-color: {ACCENT};
    outline: none;
}}

/* ---------- cards ---------- */
QFrame[card="true"] {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}

/* ---------- tables ---------- */
QTableWidget {{
    background-color: transparent;
    border: 1px solid {BORDER};
    border-radius: 8px;
    gridline-color: transparent;
    alternate-background-color: #232325;
}}
QTableWidget::item {{
    padding: 6px;
    border: none;
}}
QTableWidget::item:selected {{
    background-color: rgba(10, 132, 255, 0.25);
}}
QHeaderView::section {{
    background-color: transparent;
    color: {TEXT_SECONDARY};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 6px;
    font-weight: 600;
}}
QTableCornerButton::section {{
    background-color: transparent;
    border: none;
}}

/* ---------- scrollbars ---------- */
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER};
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: #4a4a4e;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {BORDER};
    border-radius: 4px;
    min-width: 30px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

/* ---------- progress bars (rubric scores) ---------- */
QProgressBar {{
    background-color: {BORDER};
    border: none;
    border-radius: 4px;
    max-height: 8px;
    text-align: center;
}}
QProgressBar::chunk {{
    border-radius: 4px;
}}

QToolTip {{
    background-color: {CARD_HOVER};
    color: {TEXT};
    border: 1px solid #4a4a4e;
    padding: 5px;
}}
QMessageBox {{
    background-color: {CARD};
}}
"""


def apply_theme(app: QApplication):
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(BG))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Base, QColor(CARD))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#232325"))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor(CARD))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("white"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(TEXT_MUTED))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(CARD_HOVER))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT))
    app.setPalette(palette)
    app.setStyleSheet(QSS)
