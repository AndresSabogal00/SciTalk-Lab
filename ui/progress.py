"""Progress tab: stat tiles, score-evolution chart, session history table."""

import json

import pyqtgraph as pg
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.scenarios import DISCIPLINES, SCENARIOS_BY_ID
from ui import theme

pg.setConfigOptions(antialias=True)

SERIES = [
    ("technical_vocabulary", "Technical vocabulary", "o"),
    ("clarity", "Clarity", "s"),
    ("register", "Register", "t"),
]


class StatTile(QFrame):
    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self.setProperty("card", True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(2)
        self.value = QLabel("—")
        self.value.setStyleSheet("font-size: 26px; font-weight: 700; border: none;")
        caption = QLabel(label)
        caption.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 12px; border: none;"
        )
        lay.addWidget(self.value)
        lay.addWidget(caption)


class ProgressView(QWidget):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 32, 40, 32)
        outer.setSpacing(16)

        title = QLabel("Progress")
        title.setProperty("title", True)
        outer.addWidget(title)

        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        self.tile_sessions = StatTile("sessions completed")
        self.tile_streak = StatTile("day streak 🔥")
        self.tile_words = StatTile("words tracked")
        self.tile_avg = StatTile("avg score, last 5 sessions")
        for t in (self.tile_sessions, self.tile_streak, self.tile_words, self.tile_avg):
            tiles.addWidget(t)
        outer.addLayout(tiles)

        chart_title = QLabel("SCORE EVOLUTION")
        chart_title.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 11px; font-weight: 700; "
            "letter-spacing: 1px;"
        )
        outer.addWidget(chart_title)

        self.plot = pg.PlotWidget(background=theme.BG)
        self.plot.setMinimumHeight(240)
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.hideButtons()
        self.plot.setMenuEnabled(False)
        self.plot.setYRange(0, 10.5, padding=0)
        self.plot.showGrid(x=False, y=True, alpha=0.15)
        axis_pen = pg.mkPen(theme.CHART_AXIS, width=1)
        for side in ("left", "bottom"):
            ax = self.plot.getAxis(side)
            ax.setPen(axis_pen)
            ax.setTextPen(pg.mkPen(theme.TEXT_SECONDARY))
        self.legend = self.plot.addLegend(
            offset=(8, 8), labelTextColor=theme.TEXT, brush=pg.mkBrush(0, 0, 0, 0)
        )
        outer.addWidget(self.plot)

        self.empty_label = QLabel(
            "Complete your first practice session to see your evolution here."
        )
        self.empty_label.setProperty("subtitle", True)
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setMinimumHeight(120)
        outer.addWidget(self.empty_label)

        history_title = QLabel("SESSION HISTORY")
        history_title.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 11px; font-weight: 700; "
            "letter-spacing: 1px;"
        )
        outer.addWidget(history_title)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Date", "Scenario", "Discipline", "Vocab", "Clarity", "Register"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        outer.addWidget(self.table, stretch=1)

    def refresh(self):
        sessions = self.db.get_sessions(completed_only=True)
        scored = [s for s in sessions if s["technical_vocabulary"] is not None]

        self.tile_sessions.value.setText(str(len(sessions)))
        self.tile_streak.value.setText(str(self.db.get_streak()))
        self.tile_words.value.setText(str(len(self.db.get_all_words())))

        last5 = scored[-5:]
        if last5:
            vals = []
            for s in last5:
                for key, _label, _sym in SERIES:
                    if s[key] is not None:
                        vals.append(s[key])
            self.tile_avg.value.setText(f"{sum(vals) / len(vals):.1f}" if vals else "—")
        else:
            self.tile_avg.value.setText("—")

        self._plot_scores(scored)
        self._fill_history(sessions)

    def _plot_scores(self, scored: list[dict]):
        self.plot.clear()
        self.legend.clear()
        has_data = len(scored) >= 1
        self.plot.setVisible(has_data)
        self.empty_label.setVisible(not has_data)
        if not has_data:
            return

        xs = list(range(1, len(scored) + 1))
        for key, label, symbol in SERIES:
            color = theme.CHART_SERIES[key]
            ys = [s[key] for s in scored]
            # Skip gaps (sessions where this score failed to parse).
            pts = [(x, y) for x, y in zip(xs, ys) if y is not None]
            if not pts:
                continue
            item = self.plot.plot(
                [p[0] for p in pts],
                [p[1] for p in pts],
                pen=pg.mkPen(color, width=2),
                symbol=symbol,
                symbolSize=8,
                symbolBrush=color,
                symbolPen=pg.mkPen(theme.BG, width=1),
                name=label,
            )
            item.setSkipFiniteCheck(True)

        dates = [s["started_at"][5:10] for s in scored]  # MM-DD
        step = max(1, len(xs) // 10)
        ticks = [(x, dates[x - 1]) for x in xs[::step]]
        self.plot.getAxis("bottom").setTicks([ticks])
        self.plot.setXRange(0.5, len(xs) + 0.5, padding=0)

    def _fill_history(self, sessions: list[dict]):
        self.table.setRowCount(len(sessions))
        for row, s in enumerate(reversed(sessions)):
            scenario = SCENARIOS_BY_ID.get(s["scenario"])
            scen_name = f"{scenario.icon} {scenario.title}" if scenario else s["scenario"]
            disc = DISCIPLINES.get(s["discipline"], s["discipline"]).split("·")[0].strip()
            self.table.setItem(row, 0, QTableWidgetItem(s["started_at"][:16].replace("T", "  ")))
            self.table.setItem(row, 1, QTableWidgetItem(scen_name))
            self.table.setItem(row, 2, QTableWidgetItem(disc))
            for col, key in ((3, "technical_vocabulary"), (4, "clarity"), (5, "register")):
                val = s[key]
                item = QTableWidgetItem("—" if val is None else str(val))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if val is not None:
                    item.setForeground(pg.mkColor(theme.score_color(val)))
                self.table.setItem(row, col, item)
