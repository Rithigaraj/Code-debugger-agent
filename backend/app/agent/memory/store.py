from __future__ import annotations
import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


class SessionMemory:
    def __init__(self, session_id: str | None = None):
        self.session_id = session_id or str(uuid.uuid4())[:12]
        self.messages: list[dict[str, Any]] = []
        self.tool_history: list[dict[str, Any]] = []
        self.context: dict[str, Any] = {
            "current_code": "",
            "current_language": "auto",
            "current_file": None,
            "issues_found": [],
            "fixes_applied": [],
            "code_before_fix": "",
        }
        self.created_at = datetime.utcnow().isoformat()

    def add_message(self, role: str, content: str, metadata: dict | None = None):
        self.messages.append({
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
            "metadata": metadata or {},
        })

    def add_tool_call(self, tool_name: str, arguments: dict, result: dict):
        self.tool_history.append({
            "tool": tool_name,
            "arguments": arguments,
            "result": result,
            "timestamp": datetime.utcnow().isoformat(),
        })

    def update_context(self, **kwargs):
        self.context.update(kwargs)

    def get_context_summary(self) -> str:
        parts = []
        if self.context["current_code"]:
            lang = self.context["current_language"]
            lines = len(self.context["current_code"].split("\n"))
            parts.append(f"Code: {lang}, {lines} lines")
        if self.context["current_file"]:
            parts.append(f"File: {self.context['current_file']}")
        if self.context["issues_found"]:
            parts.append(f"Issues: {len(self.context['issues_found'])}")
        if self.context["fixes_applied"]:
            parts.append(f"Fixes applied: {len(self.context['fixes_applied'])}")
        return " | ".join(parts) if parts else "No context"


class MemoryStore:
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or str(Path(__file__).resolve().parent.parent.parent.parent / "data" / "memory.db")
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    created_at TEXT,
                    updated_at TEXT,
                    context TEXT,
                    summary TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    role TEXT,
                    content TEXT,
                    metadata TEXT,
                    timestamp TEXT,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS patterns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    language TEXT,
                    error_type TEXT,
                    fix_pattern TEXT,
                    occurrence_count INTEGER DEFAULT 1,
                    last_seen TEXT,
                    UNIQUE(language, error_type, fix_pattern)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tool_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    tool_name TEXT,
                    arguments TEXT,
                    result TEXT,
                    timestamp TEXT,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
                )
            """)

    def save_session(self, memory: SessionMemory):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO sessions (session_id, created_at, updated_at, context, summary) VALUES (?, ?, ?, ?, ?)",
                (memory.session_id, memory.created_at, datetime.utcnow().isoformat(),
                 json.dumps(memory.context), memory.get_context_summary()),
            )
            for msg in memory.messages[-50:]:
                conn.execute(
                    "INSERT INTO messages (session_id, role, content, metadata, timestamp) VALUES (?, ?, ?, ?, ?)",
                    (memory.session_id, msg["role"], msg["content"],
                     json.dumps(msg.get("metadata", {})), msg["timestamp"]),
                )
            for tool in memory.tool_history[-100:]:
                conn.execute(
                    "INSERT INTO tool_history (session_id, tool_name, arguments, result, timestamp) VALUES (?, ?, ?, ?, ?)",
                    (memory.session_id, tool["tool"], json.dumps(tool["arguments"]),
                     json.dumps(tool["result"]), tool["timestamp"]),
                )

    def record_pattern(self, language: str, error_type: str, fix_pattern: str):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO patterns (language, error_type, fix_pattern, occurrence_count, last_seen)
                   VALUES (?, ?, ?, 1, ?)
                   ON CONFLICT(language, error_type, fix_pattern)
                   DO UPDATE SET occurrence_count = occurrence_count + 1, last_seen = ?""",
                (language, error_type, fix_pattern, datetime.utcnow().isoformat(), datetime.utcnow().isoformat()),
            )

    def get_patterns(self, language: str | None = None, limit: int = 20) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            if language:
                rows = conn.execute(
                    "SELECT * FROM patterns WHERE language = ? ORDER BY occurrence_count DESC LIMIT ?",
                    (language, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM patterns ORDER BY occurrence_count DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def get_recent_sessions(self, limit: int = 10) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM sessions ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_session_history(self, session_id: str) -> dict | None:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            session = conn.execute(
                "SELECT * FROM sessions WHERE session_id = ?", (session_id,),
            ).fetchone()
            if not session:
                return None
            messages = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY timestamp",
                (session_id,),
            ).fetchall()
            return {
                "session": dict(session),
                "messages": [dict(m) for m in messages],
            }
