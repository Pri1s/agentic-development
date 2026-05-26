"""Minimal local mailbox for peer-to-peer Pi agent communication.

This is the only module that touches SQLite.  The mailbox is deliberately
small: agents can register themselves, send messages, poll pending inbox
messages, and wait for a reply by parent message ID.
"""

from __future__ import annotations

import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().with_name("mailbox.db")
SQLITE_TIMEOUT_SECONDS = 5.0
POLL_SLEEP_SECONDS = 0.25

Message = dict[str, Any]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=SQLITE_TIMEOUT_SECONDS)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create mailbox tables if needed.

    Safe to call repeatedly and concurrently from multiple local agents.
    """
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agents (
                agent_id TEXT PRIMARY KEY,
                instructions TEXT,
                last_seen TEXT NOT NULL,
                online INTEGER NOT NULL DEFAULT 0 CHECK (online IN (0, 1))
            )
            """
        )

        # Migration for mailboxes created before the online status column.
        # SQLite versions commonly available on macOS do not support
        # "ADD COLUMN IF NOT EXISTS", so check table_info first.
        agent_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(agents)").fetchall()
        }
        if "online" not in agent_columns:
            conn.execute(
                """
                ALTER TABLE agents
                ADD COLUMN online INTEGER NOT NULL DEFAULT 0 CHECK (online IN (0, 1))
                """
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                parent_id TEXT NOT NULL DEFAULT '',
                sender_id TEXT NOT NULL,
                recipient_id TEXT NOT NULL,
                body TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('pending', 'read')),
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_messages_inbox
            ON messages (recipient_id, status, created_at)
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_messages_parent
            ON messages (parent_id)
            """
        )


def register(agent_id: str, instructions: str | None = None) -> None:
    """Insert or update an agent registration and mark it online."""
    init_db()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO agents (agent_id, instructions, last_seen, online)
            VALUES (?, ?, ?, 1)
            ON CONFLICT(agent_id) DO UPDATE SET
                instructions = COALESCE(excluded.instructions, agents.instructions),
                last_seen = excluded.last_seen,
                online = 1
            """,
            (agent_id, instructions, _now()),
        )


def unregister(agent_id: str) -> None:
    """Mark an agent offline while preserving its registration row."""
    init_db()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO agents (agent_id, instructions, last_seen, online)
            VALUES (?, NULL, ?, 0)
            ON CONFLICT(agent_id) DO UPDATE SET
                last_seen = excluded.last_seen,
                online = 0
            """,
            (agent_id, _now()),
        )


def is_online(agent_id: str, stale_after_seconds: float = 30) -> bool:
    """Return whether an agent is marked online and recently heartbeated."""
    init_db()
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT online, last_seen
            FROM agents
            WHERE agent_id = ?
            """,
            (agent_id,),
        ).fetchone()

    if row is None or not bool(row["online"]):
        return False

    try:
        last_seen = _parse_timestamp(row["last_seen"])
    except (TypeError, ValueError):
        return False

    age = (datetime.now(timezone.utc) - last_seen).total_seconds()
    return age <= stale_after_seconds


def send(
    sender_id: str,
    recipient_id: str,
    body: str,
    parent_id: str | None = None,
) -> str:
    """Write one pending message and return its generated message ID."""
    init_db()
    message_id = str(uuid.uuid4())
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO messages
                (id, parent_id, sender_id, recipient_id, body, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'pending', ?)
            """,
            (message_id, parent_id or "", sender_id, recipient_id, body, _now()),
        )
    return message_id


def poll(agent_id: str, limit: int | None = None) -> list[Message]:
    """Return pending messages for agent_id and mark them read atomically."""
    init_db()
    conn = _connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        query = """
            SELECT id, parent_id, sender_id, recipient_id, body, status, created_at
            FROM messages
            WHERE recipient_id = ? AND status = 'pending'
            ORDER BY created_at ASC, id ASC
        """
        params: tuple[Any, ...]
        if limit is not None:
            query += " LIMIT ?"
            params = (agent_id, limit)
        else:
            params = (agent_id,)

        rows = conn.execute(query, params).fetchall()
        ids = [row["id"] for row in rows]
        if ids:
            placeholders = ",".join("?" for _ in ids)
            conn.execute(
                f"UPDATE messages SET status = 'read' WHERE id IN ({placeholders})",
                ids,
            )
        conn.commit()
        return [dict(row) for row in rows]
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def await_reply(
    agent_id: str,
    parent_id: str,
    timeout: float | None = None,
    poll_interval: float = POLL_SLEEP_SECONDS,
) -> Message | None:
    """Block until this agent receives a message replying to parent_id.

    This is a convenience wrapper built on top of poll(). Messages for the
    same agent that do not match parent_id are still marked read by poll().
    Callers that need to process unrelated messages while waiting should run
    their own wait loop around poll().
    """
    deadline = None if timeout is None else time.monotonic() + timeout

    while True:
        for message in poll(agent_id):
            if message["parent_id"] == parent_id:
                return message

        if deadline is not None and time.monotonic() >= deadline:
            return None
        time.sleep(poll_interval)
