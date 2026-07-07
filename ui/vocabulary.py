"""Vocabulary tab: SM-2 flashcard review + full word list."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.spaced_repetition import review
from ui import theme

GRADE_BUTTONS = [
    ("Again", "again", theme.DANGER),
    ("Hard", "hard", theme.WARNING),
    ("Good", "good", theme.ACCENT),
    ("Easy", "easy", theme.SUCCESS),
]


class VocabularyView(QWidget):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.queue: list[dict] = []
        self.current: dict | None = None
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 32, 40, 32)
        outer.setSpacing(16)

        title = QLabel("Vocabulary")
        title.setProperty("title", True)
        outer.addWidget(title)
        self.summary = QLabel("")
        self.summary.setProperty("subtitle", True)
        outer.addWidget(self.summary)

        self.stack = QStackedWidget()

        # -- page 0: idle / start review
        idle = QWidget()
        il = QVBoxLayout(idle)
        il.setContentsMargins(0, 8, 0, 0)
        self.review_btn = QPushButton("Review due words")
        self.review_btn.setProperty("accent", True)
        self.review_btn.setMinimumHeight(42)
        self.review_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.review_btn.clicked.connect(self._start_review)
        il.addWidget(self.review_btn)
        il.addStretch()
        self.stack.addWidget(idle)

        # -- page 1: flashcard
        card_page = QWidget()
        cl = QVBoxLayout(card_page)
        cl.setContentsMargins(0, 8, 0, 0)
        cl.setSpacing(14)

        self.card = QFrame()
        self.card.setProperty("card", True)
        self.card.setMinimumHeight(220)
        cc = QVBoxLayout(self.card)
        cc.setContentsMargins(28, 24, 28, 24)
        self.term_label = QLabel("")
        self.term_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.term_label.setWordWrap(True)
        self.term_label.setStyleSheet(
            "font-size: 28px; font-weight: 700; border: none;"
        )
        self.hint_label = QLabel("")
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 14px; border: none;"
        )
        cc.addStretch()
        cc.addWidget(self.term_label)
        cc.addWidget(self.hint_label)
        cc.addStretch()
        cl.addWidget(self.card)

        self.reveal_btn = QPushButton("Show context")
        self.reveal_btn.setMinimumHeight(40)
        self.reveal_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reveal_btn.clicked.connect(self._reveal)
        cl.addWidget(self.reveal_btn)

        grades = QHBoxLayout()
        grades.setSpacing(10)
        self.grade_buttons = []
        for label, grade, color in GRADE_BUTTONS:
            btn = QPushButton(label)
            btn.setMinimumHeight(40)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(f"""
                QPushButton {{
                    border: 1px solid {color}; color: {color};
                    background: transparent; border-radius: 8px; font-weight: 600;
                }}
                QPushButton:hover {{ background-color: {theme.CARD}; }}
            """)
            btn.clicked.connect(lambda _c, g=grade: self._grade(g))
            grades.addWidget(btn)
            self.grade_buttons.append(btn)
        cl.addLayout(grades)
        grade_hint = QLabel(
            "How well could you explain / use this term out loud right now?"
        )
        grade_hint.setProperty("secondary", True)
        grade_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.addWidget(grade_hint)
        cl.addStretch()
        self.stack.addWidget(card_page)

        outer.addWidget(self.stack)

        # -- all words table
        table_title = QLabel("ALL TRACKED WORDS")
        table_title.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 11px; font-weight: 700; "
            "letter-spacing: 1px;"
        )
        outer.addWidget(table_title)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Term", "Next review", "Interval", "Reps", ""]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        outer.addWidget(self.table, stretch=1)

    # ---------------------------------------------------------------- state

    def refresh(self):
        due = self.db.get_due_words(limit=100)
        total = self.db.get_all_words()
        self.summary.setText(
            f"{len(due)} word(s) due today  ·  {len(total)} tracked in total. "
            "Due words are also woven into your next practice scenario."
        )
        self.review_btn.setEnabled(bool(due))
        self.review_btn.setText(
            f"Review {len(due)} due word(s)" if due else "All caught up 🎉"
        )
        if not (self.queue or self.current):
            self.stack.setCurrentIndex(0)
        self._fill_table(total)

    def _fill_table(self, words: list[dict]):
        self.table.setRowCount(len(words))
        for row, w in enumerate(words):
            self.table.setItem(row, 0, QTableWidgetItem(w["term"]))
            self.table.setItem(row, 1, QTableWidgetItem(w["next_review"]))
            self.table.setItem(
                row, 2, QTableWidgetItem(f'{int(w["interval_days"])} d')
            )
            self.table.setItem(row, 3, QTableWidgetItem(str(w["repetitions"])))
            delete = QPushButton("✕")
            delete.setFixedSize(28, 28)
            delete.setCursor(Qt.CursorShape.PointingHandCursor)
            delete.setToolTip(f'Remove "{w["term"]}"')
            delete.setStyleSheet(
                f"QPushButton {{ border: none; color: {theme.TEXT_MUTED}; "
                "background: transparent; }"
                f"QPushButton:hover {{ color: {theme.DANGER}; }}"
            )
            delete.clicked.connect(lambda _c, wid=w["id"]: self._delete(wid))
            self.table.setCellWidget(row, 4, delete)

    def _delete(self, word_id: int):
        confirm = QMessageBox.question(
            self, "Remove word", "Remove this word from your deck?"
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.db.delete_word(word_id)
            self.queue = [w for w in self.queue if w["id"] != word_id]
            if self.current and self.current["id"] == word_id:
                self.current = None
                self._next_card()
            self.refresh()

    # --------------------------------------------------------------- review

    def _start_review(self):
        self.queue = self.db.get_due_words(limit=100)
        self.current = None
        self._next_card()

    def _next_card(self):
        if not self.queue:
            self.current = None
            self.stack.setCurrentIndex(0)
            self.refresh()
            return
        self.current = self.queue.pop(0)
        self.term_label.setText(self.current["term"])
        self.hint_label.setText("")
        self.reveal_btn.setEnabled(bool(self.current["note"]))
        self.reveal_btn.setText("Show context" if self.current["note"] else "No context saved")
        self.stack.setCurrentIndex(1)

    def _reveal(self):
        if self.current:
            self.hint_label.setText(
                f'{self.current["note"]}\n\nSay a sentence out loud using '
                f'“{self.current["term"]}” before grading yourself.'
            )

    def _grade(self, grade: str):
        if not self.current:
            return
        w = self.current
        result = review(
            w["ease_factor"], w["interval_days"], w["repetitions"], grade
        )
        self.db.update_word_review(
            w["id"], result.ease_factor, result.interval_days,
            result.repetitions, result.next_review,
        )
        self._next_card()
