"""SQLite persistence layer (WAL mode) shared by backend and frontend."""

from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Optional

DEFAULT_PREFERENCES: dict[str, Any] = {
    "enable_transcript": True,
    "enable_translation": True,
    "target_language": os.getenv("TARGET_LANGUAGE", "English"),
    "enable_summary": True,
    "enable_facts": True,
    "enable_decisions": True,
    "enable_actions": True,
    "enable_reminders": True,
    "audio_source": os.getenv("INPUT_MODE", "demo").lower(),
}


def _hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt_bytes = salt or os.urandom(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt_bytes,
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    return f"{salt_bytes.hex()}${digest.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt_hex, digest_hex = stored_hash.split("$", 1)
    try:
        salt_bytes = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt_bytes,
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    return hmac.compare_digest(actual, expected)


class MeetingStore:
    def __init__(self, db_path: str = "storage/data/meetings.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS user_preferences (
                    user_id INTEGER PRIMARY KEY,
                    enable_transcript INTEGER NOT NULL DEFAULT 1,
                    enable_translation INTEGER NOT NULL DEFAULT 1,
                    target_language TEXT NOT NULL DEFAULT 'English',
                    enable_summary INTEGER NOT NULL DEFAULT 1,
                    enable_facts INTEGER NOT NULL DEFAULT 1,
                    enable_decisions INTEGER NOT NULL DEFAULT 1,
                    enable_actions INTEGER NOT NULL DEFAULT 1,
                    enable_reminders INTEGER NOT NULL DEFAULT 1,
                    audio_source TEXT NOT NULL DEFAULT 'demo',
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS app_state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS transcripts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    segment_ts TEXT NOT NULL DEFAULT '',
                    speaker TEXT,
                    text TEXT NOT NULL,
                    language TEXT NOT NULL DEFAULT 'unknown',
                    translated_text TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    fact TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    owner TEXT,
                    rationale TEXT,
                    quote TEXT
                );
                CREATE TABLE IF NOT EXISTS actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    task TEXT NOT NULL,
                    owner TEXT,
                    due TEXT,
                    time TEXT,
                    place TEXT,
                    priority TEXT NOT NULL DEFAULT 'Medium',
                    quote TEXT,
                    agent_status TEXT NOT NULL DEFAULT 'Pending',
                    agent_output TEXT NOT NULL DEFAULT '',
                    agent_updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    reminder TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS summaries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    content TEXT NOT NULL,
                    key_points_json TEXT NOT NULL DEFAULT '[]',
                    topics_json TEXT NOT NULL DEFAULT '[]'
                );
                CREATE TABLE IF NOT EXISTS pending_inputs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    text TEXT NOT NULL,
                    processed INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS llm_errors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    message TEXT NOT NULL
                );
                """
            )
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(transcripts)").fetchall()
            }
            if "language" not in cols:
                conn.execute(
                    "ALTER TABLE transcripts ADD COLUMN language TEXT NOT NULL DEFAULT 'unknown'"
                )
            if "translated_text" not in cols:
                conn.execute(
                    "ALTER TABLE transcripts ADD COLUMN translated_text TEXT NOT NULL DEFAULT ''"
                )
            if "segment_ts" not in cols:
                conn.execute(
                    "ALTER TABLE transcripts ADD COLUMN segment_ts TEXT NOT NULL DEFAULT ''"
                )
            if "speaker" not in cols:
                conn.execute("ALTER TABLE transcripts ADD COLUMN speaker TEXT")

            pref_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(user_preferences)").fetchall()
            }
            if "enable_decisions" not in pref_cols:
                conn.execute(
                    "ALTER TABLE user_preferences ADD COLUMN enable_decisions INTEGER NOT NULL DEFAULT 1"
                )

            sum_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(summaries)").fetchall()
            }
            if "key_points_json" not in sum_cols:
                conn.execute(
                    "ALTER TABLE summaries ADD COLUMN key_points_json TEXT NOT NULL DEFAULT '[]'"
                )
            if "topics_json" not in sum_cols:
                conn.execute(
                    "ALTER TABLE summaries ADD COLUMN topics_json TEXT NOT NULL DEFAULT '[]'"
                )

            action_info = conn.execute("PRAGMA table_info(actions)").fetchall()
            action_cols = {row["name"]: row for row in action_info}
            if action_cols.get("owner") and action_cols["owner"]["notnull"] == 1:
                conn.executescript(
                    """
                    CREATE TABLE actions_migrated (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TEXT NOT NULL,
                        task TEXT NOT NULL,
                        owner TEXT,
                        due TEXT,
                        time TEXT,
                        place TEXT,
                        priority TEXT NOT NULL DEFAULT 'Medium',
                        quote TEXT
                    );
                    INSERT INTO actions_migrated (id, timestamp, task, owner, priority)
                    SELECT id, timestamp, task, NULLIF(owner, 'Unassigned'), priority FROM actions;
                    DROP TABLE actions;
                    ALTER TABLE actions_migrated RENAME TO actions;
                    """
                )
            else:
                for col_name, col_def in (
                    ("due", "TEXT"),
                    ("time", "TEXT"),
                    ("place", "TEXT"),
                    ("quote", "TEXT"),
                    ("agent_status", "TEXT NOT NULL DEFAULT 'Pending'"),
                    ("agent_output", "TEXT NOT NULL DEFAULT ''"),
                    ("agent_updated_at", "TEXT"),
                ):
                    if col_name not in action_cols:
                        conn.execute(f"ALTER TABLE actions ADD COLUMN {col_name} {col_def}")

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    # --- Auth & Preferences ---

    def create_user(self, username: str, password: str) -> tuple[bool, str, Optional[int]]:
        clean_user = username.strip().lower()
        if len(clean_user) < 3:
            return (False, "Username must be at least 3 characters.", None)
        if len(password) < 6:
            return (False, "Password must be at least 6 characters.", None)
        try:
            with self._connect() as conn:
                cur = conn.execute(
                    "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                    (clean_user, _hash_password(password), self._now()),
                )
                return (True, "Account created.", int(cur.lastrowid))
        except sqlite3.IntegrityError:
            return (False, "Username already exists.", None)

    def authenticate_user(self, username: str, password: str) -> Optional[dict[str, Any]]:
        clean_user = username.strip().lower()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, username, password_hash FROM users WHERE username = ?",
                (clean_user,),
            ).fetchone()
        if not row or not _verify_password(password, row["password_hash"]):
            return None
        return {"id": int(row["id"]), "username": row["username"]}

    def set_active_user(self, user_id: Optional[int]) -> None:
        with self._connect() as conn:
            if user_id is None:
                conn.execute("DELETE FROM app_state WHERE key = 'active_user_id'")
            else:
                conn.execute(
                    "INSERT INTO app_state (key, value) VALUES ('active_user_id', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (str(user_id),),
                )

    def get_active_user_id(self) -> Optional[int]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM app_state WHERE key = 'active_user_id'"
            ).fetchone()
        if not row:
            return None
        try:
            return int(row["value"])
        except ValueError:
            return None

    def has_saved_preferences(self, user_id: int) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM user_preferences WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        return row is not None

    def get_preferences(self, user_id: Optional[int] = None) -> dict[str, Any]:
        uid = user_id if user_id is not None else self.get_active_user_id()
        if uid is None:
            return dict(DEFAULT_PREFERENCES)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM user_preferences WHERE user_id = ?",
                (uid,),
            ).fetchone()
        if not row:
            return dict(DEFAULT_PREFERENCES)
        return {
            "enable_transcript": bool(row["enable_transcript"]),
            "enable_translation": bool(row["enable_translation"]),
            "target_language": row["target_language"],
            "enable_summary": bool(row["enable_summary"]),
            "enable_facts": bool(row["enable_facts"]),
            "enable_decisions": bool(row["enable_decisions"]) if "enable_decisions" in row.keys() else True,
            "enable_actions": bool(row["enable_actions"]),
            "enable_reminders": bool(row["enable_reminders"]),
            "audio_source": row["audio_source"],
        }

    def save_preferences(self, user_id: int, prefs: dict[str, Any]) -> None:
        merged = {**DEFAULT_PREFERENCES, **prefs}
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_preferences (
                    user_id, enable_transcript, enable_translation, target_language,
                    enable_summary, enable_facts, enable_decisions, enable_actions,
                    enable_reminders, audio_source, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    enable_transcript = excluded.enable_transcript,
                    enable_translation = excluded.enable_translation,
                    target_language = excluded.target_language,
                    enable_summary = excluded.enable_summary,
                    enable_facts = excluded.enable_facts,
                    enable_decisions = excluded.enable_decisions,
                    enable_actions = excluded.enable_actions,
                    enable_reminders = excluded.enable_reminders,
                    audio_source = excluded.audio_source,
                    updated_at = excluded.updated_at
                """,
                (
                    user_id,
                    int(bool(merged["enable_transcript"])),
                    int(bool(merged["enable_translation"])),
                    str(merged["target_language"]),
                    int(bool(merged["enable_summary"])),
                    int(bool(merged["enable_facts"])),
                    int(bool(merged["enable_decisions"])),
                    int(bool(merged["enable_actions"])),
                    int(bool(merged["enable_reminders"])),
                    str(merged["audio_source"]),
                    self._now(),
                ),
            )

    # --- Meeting Artifacts ---

    def add_transcript(
        self,
        text: str,
        language: str = "unknown",
        translated_text: str = "",
        segment_ts: str = "",
        speaker: Optional[str] = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO transcripts (timestamp, segment_ts, speaker, text, language, translated_text) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (self._now(), segment_ts or "", speaker, text, language or "unknown", translated_text or ""),
            )

    def get_transcripts(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT timestamp, segment_ts, speaker, text, language, translated_text "
                "FROM transcripts ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in reversed(rows)]

    def add_fact(self, fact: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO facts (timestamp, fact) VALUES (?, ?)",
                (self._now(), fact),
            )

    def get_facts(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT timestamp, fact FROM facts ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_decision(self, item: dict[str, Optional[str]]) -> bool:
        decision = (item.get("decision") or "").strip()
        if not decision:
            return False
        owner = item.get("owner")
        with self._connect() as conn:
            dup = conn.execute(
                """
                SELECT 1 FROM decisions
                WHERE lower(trim(decision)) = lower(?)
                  AND lower(coalesce(owner, '')) = lower(coalesce(?, ''))
                LIMIT 1
                """,
                (decision, owner),
            ).fetchone()
            if dup:
                return False
            conn.execute(
                "INSERT INTO decisions (timestamp, decision, owner, rationale, quote) "
                "VALUES (?, ?, ?, ?, ?)",
                (self._now(), decision, owner, item.get("rationale"), item.get("quote")),
            )
            return True

    def get_decisions(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT timestamp, decision, owner, rationale, quote FROM decisions ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_action(self, action: dict[str, Optional[str]]) -> bool:
        """Insert action if an identical (task, owner, due) does not already exist."""
        task = (action.get("task") or "").strip()
        if not task:
            return False
        owner = action.get("owner")
        due = action.get("due")
        with self._connect() as conn:
            dup = conn.execute(
                """
                SELECT 1 FROM actions
                WHERE lower(trim(task)) = lower(?)
                  AND lower(coalesce(owner, '')) = lower(coalesce(?, ''))
                  AND coalesce(due, '') = coalesce(?, '')
                LIMIT 1
                """,
                (task, owner, due),
            ).fetchone()
            if dup:
                return False
            conn.execute(
                "INSERT INTO actions (timestamp, task, owner, due, time, place, priority, quote) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    self._now(),
                    task,
                    owner,
                    due,
                    action.get("time"),
                    action.get("place"),
                    action.get("priority") or "Medium",
                    action.get("quote"),
                ),
            )
            return True

    def get_actions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, task, owner, due, time, place, priority, quote, timestamp, "
                "coalesce(agent_status, 'Pending') AS agent_status, "
                "coalesce(agent_output, '') AS agent_output, "
                "agent_updated_at "
                "FROM actions ORDER BY id DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def save_action_execution(self, action_id: int, status: str, output_json: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE actions SET agent_status = ?, agent_output = ?, agent_updated_at = ? WHERE id = ?",
                (status, output_json, self._now(), action_id),
            )

    def add_reminder(self, reminder: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO reminders (timestamp, reminder) VALUES (?, ?)",
                (self._now(), reminder),
            )

    def get_reminders(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT timestamp, reminder FROM reminders ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def save_summary(
        self,
        content: str,
        key_points: Optional[list[str]] = None,
        topics: Optional[list[str]] = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO summaries (timestamp, content, key_points_json, topics_json) VALUES (?, ?, ?, ?)",
                (
                    self._now(),
                    content,
                    json.dumps(key_points or []),
                    json.dumps(topics or []),
                ),
            )

    def get_latest_summary(self) -> str:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT content FROM summaries ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return row["content"] if row else ""

    def get_latest_structured_summary(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT content, key_points_json, topics_json, timestamp FROM summaries ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if not row:
            return {"overview": "", "key_points": [], "topics": [], "timestamp": ""}
        try:
            kp = json.loads(row["key_points_json"] or "[]")
        except json.JSONDecodeError:
            kp = []
        try:
            tp = json.loads(row["topics_json"] or "[]")
        except json.JSONDecodeError:
            tp = []
        return {
            "overview": row["content"] or "",
            "key_points": kp if isinstance(kp, list) else [],
            "topics": tp if isinstance(tp, list) else [],
            "timestamp": row["timestamp"],
        }

    def enqueue_input(self, text: str) -> None:
        cleaned = text.strip()
        if not cleaned:
            return
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO pending_inputs (timestamp, text, processed) VALUES (?, ?, 0)",
                (self._now(), cleaned),
            )

    def pop_pending_input(self) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, text FROM pending_inputs WHERE processed = 0 ORDER BY id ASC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            conn.execute(
                "UPDATE pending_inputs SET processed = 1 WHERE id = ?",
                (row["id"],),
            )
            return row["text"]

    def pending_count(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM pending_inputs WHERE processed = 0"
            ).fetchone()
        return int(row["cnt"]) if row else 0

    def add_llm_error(self, agent: str, message: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO llm_errors (timestamp, agent, message) VALUES (?, ?, ?)",
                (self._now(), agent, message.strip()[:600]),
            )

    def get_llm_errors(self, limit: int = 5) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, timestamp, agent, message FROM llm_errors ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def clear_llm_errors(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM llm_errors;")

    def clear_meeting_data(self, include_pending: bool = True) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                DELETE FROM transcripts;
                DELETE FROM facts;
                DELETE FROM decisions;
                DELETE FROM actions;
                DELETE FROM reminders;
                DELETE FROM summaries;
                DELETE FROM llm_errors;
                """
            )
            if include_pending:
                conn.execute("DELETE FROM pending_inputs;")

    def get_counts(self) -> dict[str, int]:
        with self._connect() as conn:
            counts = {}
            for table in ("transcripts", "facts", "decisions", "actions", "reminders"):
                row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {table}").fetchone()
                counts[table] = int(row["cnt"]) if row else 0
            counts["pending"] = self.pending_count()
        return counts

    def build_markdown_report(self, prefs: Optional[dict[str, Any]] = None) -> str:
        active_prefs = prefs or self.get_preferences()
        lines = ["# Meeting Report", ""]

        if active_prefs.get("enable_summary", True):
            summary = self.get_latest_summary() or "No summary generated."
            lines.extend(["## Rolling Summary", summary, ""])

        if active_prefs.get("enable_facts", True):
            facts = list(reversed(self.get_facts(limit=200)))
            lines.append("## Key Facts & Decisions")
            if facts:
                for item in facts:
                    lines.append(f"- {item['fact']}")
            else:
                lines.append("- None")
            lines.append("")

        if active_prefs.get("enable_decisions", True):
            decisions = list(reversed(self.get_decisions(limit=200)))
            lines.append("## Decisions")
            if decisions:
                for d in decisions:
                    owner = d.get("owner") or "Unstated"
                    lines.append(f"- **{d['decision']}** (Owner: {owner})")
                    if d.get("quote"):
                        lines.append(f"  - *Quote:* \"{d['quote']}\"")
            else:
                lines.append("- None")
            lines.append("")

        if active_prefs.get("enable_actions", True):
            actions = self.get_actions()
            lines.append("## Action Items")
            if actions:
                for a in actions:
                    owner = a.get("owner") or "Unstated"
                    due = a.get("due") or "Unstated"
                    place = a.get("place") or "Unstated"
                    lines.append(
                        f"- [ ] **{a['task']}** (Owner: {owner}, Due: {due}, Place: {place}, Priority: {a['priority']})"
                    )
                    if a.get("quote"):
                        lines.append(f"  - *Quote:* \"{a['quote']}\"")
            else:
                lines.append("- None")
            lines.append("")

        if active_prefs.get("enable_reminders", True):
            reminders = list(reversed(self.get_reminders(limit=200)))
            lines.append("## Reminders & Deadlines")
            if reminders:
                for r in reminders:
                    lines.append(f"- {r['reminder']}")
            else:
                lines.append("- None")
            lines.append("")

        if active_prefs.get("enable_transcript", True):
            transcripts = self.get_transcripts(limit=500)
            lines.append("## Transcript")
            if transcripts:
                for t in transcripts:
                    lang = t.get("language") or "unknown"
                    lines.append(f"- **[{t['timestamp']} | {lang}]** {t['text']}")
                    if t.get("translated_text"):
                        lines.append(f"  - *Translation ({active_prefs.get('target_language', 'English')}):* {t['translated_text']}")
            else:
                lines.append("- None")

        return "\n".join(lines) + "\n"

    def build_ics_calendar(self) -> tuple[str, int]:
        from backend.agents.reminders import build_ics_calendar

        return build_ics_calendar(self.get_actions())
