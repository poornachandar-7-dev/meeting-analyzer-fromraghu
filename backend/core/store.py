"""SQLite persistence layer shared by backend and frontend."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Any


class MeetingStore:
    def __init__(self, db_path: str = "storage/data/meetings.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS transcripts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    text TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    fact TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    task TEXT NOT NULL,
                    owner TEXT NOT NULL,
                    priority TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    reminder TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS summaries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    content TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    def add_transcript(self, text: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO transcripts (timestamp, text) VALUES (?, ?)",
                (self._now(), text),
            )

    def get_transcripts(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT timestamp, text FROM transcripts ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in reversed(rows)]

    def add_fact(self, fact: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO facts (timestamp, fact) VALUES (?, ?)",
                (self._now(), fact),
            )

    def add_action(self, action: dict[str, str]) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO actions (timestamp, task, owner, priority) VALUES (?, ?, ?, ?)",
                (
                    self._now(),
                    action.get("task", ""),
                    action.get("owner", "Unassigned"),
                    action.get("priority", "Medium"),
                ),
            )

    def get_actions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT task, owner, priority, timestamp FROM actions ORDER BY id DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def add_reminder(self, reminder: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO reminders (timestamp, reminder) VALUES (?, ?)",
                (self._now(), reminder),
            )

    def save_summary(self, content: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO summaries (timestamp, content) VALUES (?, ?)",
                (self._now(), content),
            )

    def get_latest_summary(self) -> str:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT content FROM summaries ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return row["content"] if row else ""

    def build_markdown_report(self) -> str:
        summary = self.get_latest_summary() or "No summary generated."
        actions = self.get_actions()
        lines = ["# Meeting Report", "", "## Summary", summary, "", "## Action Items"]
        if actions:
            for a in actions:
                lines.append(f"- [ ] **{a['task']}** (Owner: {a['owner']}, Priority: {a['priority']})")
        else:
            lines.append("- None")
        return "\n".join(lines) + "\n"
