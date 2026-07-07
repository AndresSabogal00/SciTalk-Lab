"""SQLite persistence layer for SciTalk Lab.

A single Database instance is shared across the app. Worker threads also
use it, so every statement runs under a lock with a connection created with
check_same_thread=False.
"""

import json
import os
import sqlite3
import threading
from datetime import date, datetime, timedelta

DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scitalk.db"
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    discipline TEXT NOT NULL,
    scenario TEXT NOT NULL,
    transcript TEXT NOT NULL DEFAULT '[]',
    technical_vocabulary INTEGER,
    clarity INTEGER,
    register INTEGER,
    fluency_notes TEXT,
    words_to_review TEXT,
    raw_feedback TEXT
);

CREATE TABLE IF NOT EXISTS vocabulary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    term TEXT NOT NULL UNIQUE COLLATE NOCASE,
    note TEXT NOT NULL DEFAULT '',
    ease_factor REAL NOT NULL DEFAULT 2.5,
    interval_days REAL NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    next_review TEXT NOT NULL,
    added_at TEXT NOT NULL,
    last_reviewed TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

DEFAULT_SETTINGS = {
    "ollama_url": "http://localhost:11434",
    "ollama_model": "llama3.2",
    "whisper_model": "small",
}


class Database:
    def __init__(self, path: str = DEFAULT_DB_PATH):
        self.path = path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.close()

    def _execute(self, sql, params=()):
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def _query(self, sql, params=()):
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    # ------------------------------------------------------------- settings

    def get_setting(self, key: str) -> str:
        rows = self._query("SELECT value FROM settings WHERE key = ?", (key,))
        if rows:
            return rows[0]["value"]
        return DEFAULT_SETTINGS.get(key, "")

    def set_setting(self, key: str, value: str):
        self._execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

    # ------------------------------------------------------------- sessions

    def create_session(self, discipline: str, scenario: str) -> int:
        cur = self._execute(
            "INSERT INTO sessions (started_at, discipline, scenario) VALUES (?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), discipline, scenario),
        )
        return cur.lastrowid

    def update_transcript(self, session_id: int, transcript: list):
        self._execute(
            "UPDATE sessions SET transcript = ? WHERE id = ?",
            (json.dumps(transcript, ensure_ascii=False), session_id),
        )

    def finish_session(self, session_id: int, feedback: dict | None, raw_feedback: str):
        """Store the rubric results. feedback may be None if parsing failed."""
        fb = feedback or {}
        notes = fb.get("fluency_notes", "")
        if isinstance(notes, list):
            notes = "\n".join(str(n) for n in notes)
        words = fb.get("words_to_review", [])
        if not isinstance(words, list):
            words = [str(words)]
        self._execute(
            "UPDATE sessions SET ended_at = ?, technical_vocabulary = ?, clarity = ?, "
            "register = ?, fluency_notes = ?, words_to_review = ?, raw_feedback = ? "
            "WHERE id = ?",
            (
                datetime.now().isoformat(timespec="seconds"),
                _to_score(fb.get("technical_vocabulary")),
                _to_score(fb.get("clarity")),
                _to_score(fb.get("register")),
                str(notes),
                json.dumps([str(w) for w in words], ensure_ascii=False),
                raw_feedback,
                session_id,
            ),
        )

    def delete_session(self, session_id: int):
        self._execute("DELETE FROM sessions WHERE id = ?", (session_id,))

    def get_sessions(self, completed_only: bool = True) -> list[dict]:
        sql = "SELECT * FROM sessions"
        if completed_only:
            sql += " WHERE ended_at IS NOT NULL"
        sql += " ORDER BY started_at ASC"
        return [dict(r) for r in self._query(sql)]

    def get_streak(self) -> int:
        """Consecutive days (ending today or yesterday) with >= 1 session."""
        rows = self._query("SELECT DISTINCT substr(started_at, 1, 10) AS d FROM sessions")
        days = set()
        for r in rows:
            try:
                days.add(date.fromisoformat(r["d"]))
            except ValueError:
                continue
        if not days:
            return 0
        today = date.today()
        anchor = today if today in days else today - timedelta(days=1)
        if anchor not in days:
            return 0
        streak = 0
        cursor = anchor
        while cursor in days:
            streak += 1
            cursor -= timedelta(days=1)
        return streak

    # ----------------------------------------------------------- vocabulary

    def add_word(self, term: str, note: str = "", source_session: int | None = None) -> bool:
        """Insert a word due immediately. Returns False if it already existed."""
        term = term.strip()
        if not term:
            return False
        try:
            self._execute(
                "INSERT INTO vocabulary (term, note, next_review, added_at) "
                "VALUES (?, ?, ?, ?)",
                (
                    term,
                    note,
                    date.today().isoformat(),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            return True
        except sqlite3.IntegrityError:
            # Already tracked: make it due again so it resurfaces.
            self._execute(
                "UPDATE vocabulary SET next_review = ? WHERE term = ? COLLATE NOCASE",
                (date.today().isoformat(), term),
            )
            return False

    def get_due_words(self, limit: int = 20) -> list[dict]:
        rows = self._query(
            "SELECT * FROM vocabulary WHERE next_review <= ? "
            "ORDER BY next_review ASC LIMIT ?",
            (date.today().isoformat(), limit),
        )
        return [dict(r) for r in rows]

    def get_all_words(self) -> list[dict]:
        rows = self._query("SELECT * FROM vocabulary ORDER BY next_review ASC")
        return [dict(r) for r in rows]

    def update_word_review(self, word_id: int, ease_factor: float,
                           interval_days: float, repetitions: int, next_review: str):
        self._execute(
            "UPDATE vocabulary SET ease_factor = ?, interval_days = ?, repetitions = ?, "
            "next_review = ?, last_reviewed = ? WHERE id = ?",
            (
                ease_factor,
                interval_days,
                repetitions,
                next_review,
                datetime.now().isoformat(timespec="seconds"),
                word_id,
            ),
        )

    def delete_word(self, word_id: int):
        self._execute("DELETE FROM vocabulary WHERE id = ?", (word_id,))


def _to_score(value) -> int | None:
    """Coerce a rubric score to an int in [1, 10], or None if hopeless."""
    try:
        n = int(round(float(value)))
    except (TypeError, ValueError):
        return None
    return max(1, min(10, n))
