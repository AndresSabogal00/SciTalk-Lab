"""Practice flow: scenario setup -> voice/text chat -> rubric feedback."""

import json
from datetime import date

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core import transcriber as audio
from core.scenarios import DISCIPLINES, SCENARIOS, build_opener, build_system_prompt
from ui import theme
from ui.help_texts import OLLAMA_HELP, model_help
from ui.workers import ChatWorker, FeedbackWorker, TranscribeWorker, WhisperWarmupWorker


# --------------------------------------------------------------------- setup


class ScenarioCard(QPushButton):
    def __init__(self, scenario, parent=None):
        super().__init__(parent)
        self.scenario_id = scenario.id
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(118)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(3)
        title = QLabel(f"{scenario.icon}  {scenario.title}")
        title.setStyleSheet("font-size: 15px; font-weight: 700; background: transparent;")
        subtitle = QLabel(scenario.subtitle)
        subtitle.setStyleSheet(
            f"color: {theme.ACCENT}; font-size: 12px; background: transparent;"
        )
        desc = QLabel(scenario.description)
        desc.setWordWrap(True)
        desc.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 12px; background: transparent;"
        )
        lay.addWidget(title)
        lay.addWidget(subtitle)
        lay.addWidget(desc)
        lay.addStretch()

        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.CARD};
                border: 1px solid {theme.BORDER};
                border-radius: 12px;
                text-align: left;
            }}
            QPushButton:hover {{ background-color: {theme.CARD_HOVER}; }}
            QPushButton:checked {{
                border: 2px solid {theme.ACCENT};
                background-color: #20344c;
            }}
        """)


class SetupView(QWidget):
    start_requested = pyqtSignal(str, str)  # discipline_key, scenario_id

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 32, 40, 32)
        outer.setSpacing(18)

        title = QLabel("Practice spoken scientific English")
        title.setProperty("title", True)
        sub = QLabel("Pick your discipline and a scenario. Your conversation partner "
                     "speaks only English — that's the point.")
        sub.setProperty("subtitle", True)
        sub.setWordWrap(True)
        outer.addWidget(title)
        outer.addWidget(sub)

        disc_label = QLabel("DISCIPLINE")
        disc_label.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 11px; font-weight: 700; "
            "letter-spacing: 1px;"
        )
        outer.addWidget(disc_label)

        self.disc_group = QButtonGroup(self)
        disc_row = QHBoxLayout()
        disc_row.setSpacing(8)
        for i, (key, label) in enumerate(DISCIPLINES.items()):
            btn = QPushButton(label.split("·")[0].strip())
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("discipline_key", key)
            btn.setStyleSheet(f"""
                QPushButton {{
                    border-radius: 15px; padding: 7px 16px;
                    background-color: {theme.CARD}; border: 1px solid {theme.BORDER};
                }}
                QPushButton:hover {{ background-color: {theme.CARD_HOVER}; }}
                QPushButton:checked {{
                    background-color: {theme.ACCENT}; border: none;
                    color: white; font-weight: 600;
                }}
            """)
            self.disc_group.addButton(btn, i)
            disc_row.addWidget(btn)
            if i == 0:
                btn.setChecked(True)
        disc_row.addStretch()
        outer.addLayout(disc_row)

        scen_label = QLabel("SCENARIO")
        scen_label.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 11px; font-weight: 700; "
            "letter-spacing: 1px;"
        )
        outer.addWidget(scen_label)

        self.scen_group = QButtonGroup(self)
        grid = QGridLayout()
        grid.setSpacing(12)
        for i, scenario in enumerate(SCENARIOS):
            card = ScenarioCard(scenario)
            self.scen_group.addButton(card, i)
            grid.addWidget(card, i // 2, i % 2)
            if i == 0:
                card.setChecked(True)
        outer.addLayout(grid)

        self.vocab_hint = QLabel("")
        self.vocab_hint.setProperty("secondary", True)
        self.vocab_hint.setWordWrap(True)
        outer.addWidget(self.vocab_hint)

        outer.addStretch()

        self.start_btn = QPushButton("Start Session")
        self.start_btn.setProperty("accent", True)
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.setMinimumHeight(42)
        self.start_btn.setStyleSheet("font-size: 15px;")
        self.start_btn.clicked.connect(self._emit_start)
        outer.addWidget(self.start_btn)

    def set_due_words(self, words: list[str]):
        if words:
            shown = ", ".join(words[:5]) + ("…" if len(words) > 5 else "")
            self.vocab_hint.setText(
                f"🎯 {len(words)} vocabulary word(s) due for review will be woven "
                f"into the conversation: {shown}"
            )
        else:
            self.vocab_hint.setText("")

    def _emit_start(self):
        disc = self.disc_group.checkedButton().property("discipline_key")
        scen = SCENARIOS[self.scen_group.checkedId()].id
        self.start_requested.emit(disc, scen)


# ---------------------------------------------------------------------- chat


class Bubble(QFrame):
    def __init__(self, text: str, role: str, parent=None):
        super().__init__(parent)
        is_user = role == "user"
        bg = theme.ACCENT if is_user else theme.CARD
        self.label = QLabel(text)
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.label.setStyleSheet(
            f"color: {'white' if is_user else theme.TEXT}; font-size: 14px; "
            "background: transparent;"
        )
        self.label.setMaximumWidth(620)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.addWidget(self.label)
        self.setStyleSheet(f"background-color: {bg}; border-radius: 14px;")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)

    def set_text(self, text: str):
        self.label.setText(text)


class ChatView(QWidget):
    session_finished = pyqtSignal(int, list, str, str)  # id, transcript, disc, scen
    session_abandoned = pyqtSignal()

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.client = None
        self.transcriber = None
        self.recorder = audio.Recorder()
        self.mic_available = False
        self.session_id = None
        self.discipline = ""
        self.scenario_id = ""
        self.messages = []  # full history incl. system
        self._chat_worker = None
        self._stt_worker = None
        self._warmup_worker = None
        self._stream_bubble = None
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Header
        header = QWidget()
        header.setStyleSheet(f"border-bottom: 1px solid {theme.CARD};")
        h = QHBoxLayout(header)
        h.setContentsMargins(24, 14, 24, 14)
        self.header_label = QLabel("")
        self.header_label.setStyleSheet("font-size: 16px; font-weight: 700; border: none;")
        self.header_sub = QLabel("")
        self.header_sub.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 12px; border: none;"
        )
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title_box.addWidget(self.header_label)
        title_box.addWidget(self.header_sub)
        h.addLayout(title_box)
        h.addStretch()
        self.end_btn = QPushButton("End Session ➜ Feedback")
        self.end_btn.setProperty("accent", True)
        self.end_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.end_btn.clicked.connect(self._end_session)
        self.abandon_btn = QPushButton("Discard")
        self.abandon_btn.setProperty("danger", True)
        self.abandon_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.abandon_btn.clicked.connect(self._abandon)
        h.addWidget(self.abandon_btn)
        h.addWidget(self.end_btn)
        outer.addWidget(header)

        # Message list
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        container = QWidget()
        self.msg_layout = QVBoxLayout(container)
        self.msg_layout.setContentsMargins(24, 18, 24, 18)
        self.msg_layout.setSpacing(10)
        self.msg_layout.addStretch()
        self.scroll.setWidget(container)
        self.scroll.verticalScrollBar().rangeChanged.connect(
            lambda _lo, hi: self.scroll.verticalScrollBar().setValue(hi)
        )
        outer.addWidget(self.scroll, stretch=1)

        # Status line
        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: 12px;")
        self.status.setContentsMargins(24, 0, 24, 4)
        outer.addWidget(self.status)

        # Input bar
        bar = QWidget()
        bar.setStyleSheet(f"border-top: 1px solid {theme.CARD};")
        b = QHBoxLayout(bar)
        b.setContentsMargins(24, 12, 24, 16)
        b.setSpacing(10)

        self.ptt_btn = QPushButton("🎙  Hold to talk")
        self.ptt_btn.setMinimumHeight(44)
        self.ptt_btn.setMinimumWidth(170)
        self.ptt_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._style_ptt(recording=False)
        self.ptt_btn.pressed.connect(self._ptt_pressed)
        self.ptt_btn.released.connect(self._ptt_released)
        b.addWidget(self.ptt_btn)

        self.text_input = QLineEdit()
        self.text_input.setPlaceholderText("…or type your answer here (fallback)")
        self.text_input.setMinimumHeight(44)
        self.text_input.returnPressed.connect(self._send_typed)
        b.addWidget(self.text_input, stretch=1)

        self.send_btn = QPushButton("Send")
        self.send_btn.setMinimumHeight(44)
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.clicked.connect(self._send_typed)
        b.addWidget(self.send_btn)
        outer.addWidget(bar)

    def _style_ptt(self, recording: bool):
        if recording:
            self.ptt_btn.setText("●  Recording — release to send")
            self.ptt_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {theme.DANGER}; color: white; border: none;
                    border-radius: 22px; font-size: 14px; font-weight: 700;
                }}
            """)
        else:
            self.ptt_btn.setText("🎙  Hold to talk")
            self.ptt_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {theme.ACCENT}; color: white; border: none;
                    border-radius: 22px; font-size: 14px; font-weight: 600;
                }}
                QPushButton:hover {{ background-color: {theme.ACCENT_HOVER}; }}
                QPushButton:disabled {{ background-color: #1e3a5c; color: #8ea9c4; }}
            """)

    # ------------------------------------------------------------ lifecycle

    def begin_session(self, client, transcriber, discipline: str, scenario_id: str):
        self.client = client
        self.transcriber = transcriber
        self.discipline = discipline
        self.scenario_id = scenario_id

        scenario = next(s for s in SCENARIOS if s.id == scenario_id)
        self.header_label.setText(f"{scenario.icon}  {scenario.title}")
        self.header_sub.setText(
            f"{DISCIPLINES[discipline]}  ·  {self.client.model} via Ollama"
        )

        # Clear previous conversation bubbles (keep the trailing stretch).
        while self.msg_layout.count() > 1:
            item = self.msg_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        due = [w["term"] for w in self.db.get_due_words()]
        system = build_system_prompt(scenario_id, discipline, due)
        opener = build_opener(scenario_id, discipline)
        self.messages = [
            {"role": "system", "content": system},
            {"role": "assistant", "content": opener},
        ]
        self.session_id = self.db.create_session(discipline, scenario_id)
        self._persist_transcript()
        self._add_bubble(opener, "assistant")

        # Mic handling: degrade to text-only mode gracefully.
        self.mic_available = audio.has_input_device()
        if self.mic_available:
            self.ptt_btn.setEnabled(True)
            self.ptt_btn.setToolTip("")
            self._warmup_whisper()
        else:
            self.ptt_btn.setEnabled(False)
            self.ptt_btn.setToolTip("No microphone detected — using text mode")
            self.status.setText("No microphone detected: text mode only.")
        self._set_busy(False)
        self.text_input.setFocus()

    def _warmup_whisper(self):
        if self.transcriber.loaded or (
            self._warmup_worker and self._warmup_worker.isRunning()
        ):
            return
        self.status.setText(
            "Loading Whisper speech model… (first ever run downloads ~460 MB)"
        )
        self._warmup_worker = WhisperWarmupWorker(self.transcriber, self)
        self._warmup_worker.done.connect(lambda: self.status.setText(""))
        self._warmup_worker.failed.connect(
            lambda e: self.status.setText(f"Speech model failed to load: {e} — text mode only.")
        )
        self._warmup_worker.start()

    # ------------------------------------------------------------- messages

    def _add_bubble(self, text: str, role: str) -> Bubble:
        bubble = Bubble(text, role)
        row = QHBoxLayout()
        if role == "user":
            row.addStretch()
            row.addWidget(bubble)
        else:
            row.addWidget(bubble)
            row.addStretch()
        self.msg_layout.insertLayout(self.msg_layout.count() - 1, row)
        return bubble

    def _send_typed(self):
        text = self.text_input.text().strip()
        if text:
            self.text_input.clear()
            self._send_user_message(text)

    def _send_user_message(self, text: str):
        if self._chat_worker and self._chat_worker.isRunning():
            return
        self._add_bubble(text, "user")
        self.messages.append({"role": "user", "content": text})
        self._persist_transcript()
        self._set_busy(True)
        self.status.setText("Thinking…")

        self._stream_bubble = self._add_bubble("…", "assistant")
        self._stream_text = ""
        self._chat_worker = ChatWorker(self.client, list(self.messages), self)
        self._chat_worker.chunk.connect(self._on_chunk)
        self._chat_worker.finished_ok.connect(self._on_reply)
        self._chat_worker.failed.connect(self._on_chat_failed)
        self._chat_worker.start()

    def _on_chunk(self, chunk: str):
        self._stream_text += chunk
        if self._stream_bubble:
            self._stream_bubble.set_text(self._stream_text)

    def _on_reply(self, full: str):
        if self._stream_bubble:
            self._stream_bubble.set_text(full.strip() or "…")
        self.messages.append({"role": "assistant", "content": full.strip()})
        self._persist_transcript()
        self.status.setText("")
        self._set_busy(False)
        self.text_input.setFocus()

    def _on_chat_failed(self, kind: str, detail: str):
        if self._stream_bubble:
            self._stream_bubble.set_text("⚠️ (no reply)")
        self.status.setText("")
        self._set_busy(False)
        if kind == "not_running":
            QMessageBox.critical(self, "Ollama is not running", OLLAMA_HELP)
        elif kind == "model_missing":
            QMessageBox.critical(self, "Model not installed", model_help(self.client.model))
        else:
            QMessageBox.critical(self, "LLM error", f"The model call failed:\n\n{detail}")

    # ---------------------------------------------------------- microphone

    def _ptt_pressed(self):
        if self._chat_worker and self._chat_worker.isRunning():
            return
        try:
            self.recorder.start()
            self._style_ptt(recording=True)
            self.status.setText("Recording…")
        except audio.MicrophoneError as e:
            self.status.setText("")
            self.mic_available = False
            self.ptt_btn.setEnabled(False)
            QMessageBox.warning(
                self, "Microphone unavailable",
                f"{e}\n\nFalling back to text mode.",
            )

    def _ptt_released(self):
        if not self.recorder.recording:
            return
        self._style_ptt(recording=False)
        clip = self.recorder.stop()
        if clip.size < audio.SAMPLE_RATE // 4:
            self.status.setText("Too short — hold the button while you speak.")
            return
        self.status.setText(
            "Transcribing…" if self.transcriber.loaded
            else "Transcribing… (loading speech model first, hang on)"
        )
        self.ptt_btn.setEnabled(False)
        self.send_btn.setEnabled(False)
        self._stt_worker = TranscribeWorker(self.transcriber, clip, self)
        self._stt_worker.done.connect(self._on_transcribed)
        self._stt_worker.failed.connect(self._on_stt_failed)
        self._stt_worker.start()

    def _on_transcribed(self, text: str):
        self.status.setText("")
        self._set_busy(False)
        if not text:
            self.status.setText("I couldn't hear anything — try again, a bit louder.")
            return
        self._send_user_message(text)

    def _on_stt_failed(self, error: str):
        self._set_busy(False)
        self.status.setText("")
        QMessageBox.warning(
            self, "Transcription failed",
            f"Whisper could not transcribe the audio:\n\n{error}\n\n"
            "You can keep going in text mode.",
        )

    # -------------------------------------------------------------- ending

    def _persist_transcript(self):
        if self.session_id is not None:
            visible = [m for m in self.messages if m["role"] != "system"]
            self.db.update_transcript(self.session_id, visible)

    def _set_busy(self, busy: bool):
        self.send_btn.setEnabled(not busy)
        self.text_input.setEnabled(not busy)
        self.end_btn.setEnabled(not busy)
        self.ptt_btn.setEnabled(not busy and self.mic_available)

    def _user_turns(self) -> int:
        return sum(1 for m in self.messages if m["role"] == "user")

    def _abandon(self):
        if self._user_turns() > 0:
            confirm = QMessageBox.question(
                self, "Discard session?",
                "This conversation will be deleted without feedback. Sure?",
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return
        if self.session_id is not None:
            self.db.delete_session(self.session_id)
            self.session_id = None
        self.session_abandoned.emit()

    def _end_session(self):
        if self._user_turns() == 0:
            QMessageBox.information(
                self, "Say something first",
                "There's nothing to evaluate yet — answer at least once "
                "(voice or text) before ending the session.",
            )
            return
        visible = [m for m in self.messages if m["role"] != "system"]
        self.session_finished.emit(
            self.session_id, visible, self.discipline, self.scenario_id
        )


# ------------------------------------------------------------------ feedback


class ScoreRow(QWidget):
    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        top = QHBoxLayout()
        self.name = QLabel(label)
        self.name.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.value = QLabel("—")
        self.value.setStyleSheet("font-size: 14px; font-weight: 700;")
        top.addWidget(self.name)
        top.addStretch()
        top.addWidget(self.value)
        lay.addLayout(top)
        self.bar = QProgressBar()
        self.bar.setRange(0, 10)
        self.bar.setTextVisible(False)
        lay.addWidget(self.bar)

    def set_score(self, score: int | None):
        color = theme.score_color(score)
        if score is None:
            self.value.setText("n/a")
            self.bar.setValue(0)
        else:
            self.value.setText(f"{score} / 10")
            self.bar.setValue(score)
        self.value.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {color};")
        self.bar.setStyleSheet(
            f"QProgressBar::chunk {{ background-color: {color}; border-radius: 4px; }}"
        )


class FeedbackView(QWidget):
    done = pyqtSignal()

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self._worker = None
        self._session_id = None
        self._dots = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 32, 40, 32)
        outer.setSpacing(16)

        self.title = QLabel("Session feedback")
        self.title.setProperty("title", True)
        outer.addWidget(self.title)

        self.loading = QLabel("Evaluating your session")
        self.loading.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 15px;")
        outer.addWidget(self.loading)

        self.scores_card = QFrame()
        self.scores_card.setProperty("card", True)
        sc = QVBoxLayout(self.scores_card)
        sc.setContentsMargins(20, 18, 20, 18)
        sc.setSpacing(14)
        self.row_vocab = ScoreRow("Technical vocabulary")
        self.row_clarity = ScoreRow("Clarity")
        self.row_register = ScoreRow("Academic register")
        for r in (self.row_vocab, self.row_clarity, self.row_register):
            sc.addWidget(r)
        outer.addWidget(self.scores_card)

        self.notes_card = QFrame()
        self.notes_card.setProperty("card", True)
        nc = QVBoxLayout(self.notes_card)
        nc.setContentsMargins(20, 16, 20, 16)
        notes_title = QLabel("Fluency notes")
        notes_title.setStyleSheet("font-weight: 700; font-size: 14px; border: none;")
        self.notes = QLabel("")
        self.notes.setWordWrap(True)
        self.notes.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.notes.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 13px; border: none;"
        )
        nc.addWidget(notes_title)
        nc.addWidget(self.notes)
        outer.addWidget(self.notes_card)

        self.words_card = QFrame()
        self.words_card.setProperty("card", True)
        wc = QVBoxLayout(self.words_card)
        wc.setContentsMargins(20, 16, 20, 16)
        words_title = QLabel("Words to review  →  added to your Vocabulary deck")
        words_title.setStyleSheet("font-weight: 700; font-size: 14px; border: none;")
        self.words = QLabel("")
        self.words.setWordWrap(True)
        self.words.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.words.setStyleSheet(
            f"color: {theme.ACCENT}; font-size: 14px; border: none;"
        )
        wc.addWidget(words_title)
        wc.addWidget(self.words)
        outer.addWidget(self.words_card)

        # Raw fallback when JSON parsing failed even after retry.
        self.raw_scroll = QScrollArea()
        self.raw_scroll.setWidgetResizable(True)
        self.raw_label = QLabel("")
        self.raw_label.setWordWrap(True)
        self.raw_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.raw_label.setStyleSheet(
            f"font-family: Menlo, Consolas, monospace; font-size: 12px; color: {theme.TEXT_SECONDARY};"
            f" background-color: {theme.CARD}; border-radius: 8px; padding: 12px;"
        )
        self.raw_scroll.setWidget(self.raw_label)
        outer.addWidget(self.raw_scroll, stretch=1)

        outer.addStretch()

        self.again_btn = QPushButton("Practice Again")
        self.again_btn.setProperty("accent", True)
        self.again_btn.setMinimumHeight(42)
        self.again_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.again_btn.clicked.connect(self.done.emit)
        outer.addWidget(self.again_btn)

    def _animate(self):
        self._dots = (self._dots + 1) % 4
        self.loading.setText("Evaluating your session with the rubric" + "." * self._dots)

    def _show_results(self, visible: bool):
        for w in (self.scores_card, self.notes_card, self.words_card):
            w.setVisible(visible)
        self.raw_scroll.setVisible(False)
        self.again_btn.setVisible(visible)

    def evaluate(self, client, session_id, transcript, discipline, scenario_id):
        self._session_id = session_id
        scenario = next(s for s in SCENARIOS if s.id == scenario_id)
        self.title.setText(f"Feedback — {scenario.title}")
        self._show_results(False)
        self.loading.setVisible(True)
        self._timer.start(350)
        self._worker = FeedbackWorker(
            client, transcript, DISCIPLINES[discipline].split("·")[0].strip(),
            scenario.title, self,
        )
        self._worker.done.connect(self._on_done)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_done(self, feedback, raw: str):
        self._timer.stop()
        self.loading.setVisible(False)
        self.db.finish_session(self._session_id, feedback, raw)

        if feedback is None:
            # Defensive path: model never produced valid JSON. Show raw text.
            self._show_results(False)
            self.raw_scroll.setVisible(True)
            self.again_btn.setVisible(True)
            self.raw_label.setText(
                "⚠️ The model did not return valid JSON (even after a retry), "
                "so here is its raw evaluation:\n\n" + raw
            )
            return

        self._show_results(True)
        self.row_vocab.set_score(_score(feedback, "technical_vocabulary"))
        self.row_clarity.set_score(_score(feedback, "clarity"))
        self.row_register.set_score(_score(feedback, "register"))

        notes = feedback.get("fluency_notes", "")
        if isinstance(notes, list):
            notes = "\n".join(f"• {n}" for n in notes)
        self.notes.setText(str(notes) or "—")

        words = feedback.get("words_to_review", [])
        if not isinstance(words, list):
            words = [str(words)]
        words = [str(w).strip() for w in words if str(w).strip()]
        if words:
            scenario = self.title.text().replace("Feedback — ", "")
            for w in words:
                self.db.add_word(
                    w, note=f"Flagged after “{scenario}” on {date.today().isoformat()}",
                    source_session=self._session_id,
                )
            self.words.setText("   ".join(f"“{w}”" for w in words))
        else:
            self.words.setText("Nothing flagged this time 🎉")

    def _on_failed(self, kind: str, detail: str):
        self._timer.stop()
        self.loading.setVisible(False)
        self._show_results(False)
        self.raw_scroll.setVisible(True)
        self.again_btn.setVisible(True)
        if kind == "not_running":
            msg = OLLAMA_HELP
        elif kind == "model_missing":
            msg = "The configured model is missing.\n\nRun: ollama pull " + detail
        else:
            msg = detail
        self.raw_label.setText(
            "⚠️ Could not evaluate the session:\n\n" + msg +
        "\n\nYour transcript was saved; the session appears in Progress without scores."
        )
        self.db.finish_session(self._session_id, None, f"evaluation failed: {detail}")


def _score(feedback: dict, key: str) -> int | None:
    try:
        n = int(round(float(feedback.get(key))))
        return max(1, min(10, n))
    except (TypeError, ValueError):
        return None


# ----------------------------------------------------------------- container


class PracticeView(QWidget):
    """Owns the setup -> chat -> feedback stack."""

    def __init__(self, db, get_client, get_transcriber, parent=None):
        super().__init__(parent)
        self.db = db
        self.get_client = get_client
        self.get_transcriber = get_transcriber

        self.stack = QStackedWidget()
        self.setup = SetupView()
        self.chat = ChatView(db)
        self.feedback = FeedbackView(db)
        for w in (self.setup, self.chat, self.feedback):
            self.stack.addWidget(w)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.stack)

        self.setup.start_requested.connect(self._start)
        self.chat.session_finished.connect(self._finish)
        self.chat.session_abandoned.connect(self._back_to_setup)
        self.feedback.done.connect(self._back_to_setup)

    def refresh(self):
        self.setup.set_due_words([w["term"] for w in self.db.get_due_words()])

    def _start(self, discipline: str, scenario_id: str):
        client = self.get_client()
        if not client.is_running():
            QMessageBox.critical(self, "Ollama is not running", OLLAMA_HELP)
            return
        try:
            if not client.has_model():
                QMessageBox.critical(
                    self, "Model not installed", model_help(client.model)
                )
                return
        except Exception:
            pass  # tags endpoint flaked; let the chat call surface real errors
        self.chat.begin_session(client, self.get_transcriber(), discipline, scenario_id)
        self.stack.setCurrentWidget(self.chat)

    def _finish(self, session_id, transcript, discipline, scenario_id):
        self.stack.setCurrentWidget(self.feedback)
        self.feedback.evaluate(
            self.get_client(), session_id, transcript, discipline, scenario_id
        )

    def _back_to_setup(self):
        self.refresh()
        self.stack.setCurrentWidget(self.setup)
