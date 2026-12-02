"""
SQLite persistence layer for MyCloudAgent.

Manages `tasks` and `execution_logs` in `storage/mycloudagent.db`.
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).resolve().parent.parent / "storage" / "mycloudagent.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS execution_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                project_id TEXT,
                action TEXT NOT NULL,
                provider TEXT,
                model TEXT,
                files_affected TEXT,
                success INTEGER NOT NULL DEFAULT 1,
                details TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def add_task(title: str) -> int:
    conn = get_connection()
    try:
        now = _utc_now()
        cur = conn.execute(
            "INSERT INTO tasks (title, status, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (title, "Pending", now, now),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_task_counts() -> dict:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT status, COUNT(*) AS n FROM tasks GROUP BY status").fetchall()
        counts = {r["status"]: r["n"] for r in rows}
        counts["total"] = sum(counts.values())
        return counts
    finally:
        conn.close()


def list_tasks(limit: int = 20) -> list[dict]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def update_task_status(task_id: int, status: str) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?",
            (status, _utc_now(), task_id),
        )
        conn.commit()
    finally:
        conn.close()


def log_execution(
    action: str,
    *,
    task_id: Optional[int] = None,
    project_id: Optional[str] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    files_affected: Optional[list[str]] = None,
    success: bool = True,
    details: Optional[str] = None,
) -> int:
    """Record an operational event in `execution_logs`."""
    conn = get_connection()
    try:
        files_json = json.dumps(files_affected) if files_affected is not None else None
        cur = conn.execute(
            """
            INSERT INTO execution_logs (
                task_id, project_id, action, provider, model,
                files_affected, success, details, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task_id,
                project_id,
                action,
                provider,
                model,
                files_json,
                1 if success else 0,
                details,
                _utc_now(),
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def list_execution_logs(limit: int = 20) -> list[dict]:
    """Fetch recent execution audit records."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM execution_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
