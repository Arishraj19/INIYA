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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'general',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memory_nodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                label TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'concept',
                summary TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                UNIQUE(label, kind)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memory_edges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER NOT NULL,
                relation TEXT NOT NULL,
                target_id INTEGER NOT NULL,
                weight REAL NOT NULL DEFAULT 1.0,
                created_at TEXT NOT NULL,
                UNIQUE(source_id, relation, target_id),
                FOREIGN KEY (source_id) REFERENCES memory_nodes(id) ON DELETE CASCADE,
                FOREIGN KEY (target_id) REFERENCES memory_nodes(id) ON DELETE CASCADE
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


def add_memory(content: str, category: str = "general") -> int:
    """Save a persistent coworker memory entry."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO memories (content, category, created_at) VALUES (?, ?, ?)",
            (content.strip(), category.strip() or "general", _utc_now()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def list_memories(limit: int = 50) -> list[dict]:
    """List saved coworker memory entries."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM memories ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def delete_memory(memory_id: int) -> None:
    """Delete a coworker memory entry by ID."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        conn.commit()
    finally:
        conn.close()


def upsert_memory_node(label: str, kind: str = "concept", summary: str = "") -> int:
    """Insert or update a memory graph node and return its ID."""
    clean_label = label.strip()
    clean_kind = kind.strip() or "concept"
    if not clean_label:
        raise ValueError("Node label is required.")
    conn = get_connection()
    try:
        now = _utc_now()
        conn.execute(
            """
            INSERT INTO memory_nodes (label, kind, summary, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(label, kind) DO UPDATE SET
                summary = CASE WHEN excluded.summary != '' THEN excluded.summary ELSE memory_nodes.summary END,
                updated_at = excluded.updated_at
            """,
            (clean_label, clean_kind, summary.strip(), now),
        )
        row = conn.execute(
            "SELECT id FROM memory_nodes WHERE label = ? AND kind = ?",
            (clean_label, clean_kind),
        ).fetchone()
        conn.commit()
        return int(row["id"])
    finally:
        conn.close()


def add_memory_edge(source_id: int, relation: str, target_id: int, weight: float = 1.0) -> int:
    """Create or update a directed relation between two memory graph nodes."""
    rel = relation.strip() or "relates_to"
    conn = get_connection()
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(
            """
            INSERT INTO memory_edges (source_id, relation, target_id, weight, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(source_id, relation, target_id) DO UPDATE SET weight = excluded.weight
            """,
            (source_id, rel, target_id, float(weight), _utc_now()),
        )
        row = conn.execute(
            "SELECT id FROM memory_edges WHERE source_id = ? AND relation = ? AND target_id = ?",
            (source_id, rel, target_id),
        ).fetchone()
        conn.commit()
        return int(row["id"])
    finally:
        conn.close()


def get_memory_graph(limit_nodes: int = 100) -> dict:
    """Return all nodes and resolved edges for visualization and retrieval."""
    conn = get_connection()
    try:
        nodes = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM memory_nodes ORDER BY updated_at DESC LIMIT ?", (limit_nodes,)
            ).fetchall()
        ]
        edges = [
            dict(r)
            for r in conn.execute(
                """
                SELECT e.id, e.source_id, s.label AS source_label, s.kind AS source_kind,
                       e.relation, e.target_id, t.label AS target_label, t.kind AS target_kind,
                       e.weight
                FROM memory_edges e
                JOIN memory_nodes s ON s.id = e.source_id
                JOIN memory_nodes t ON t.id = e.target_id
                ORDER BY e.id DESC
                """
            ).fetchall()
        ]
        return {"nodes": nodes, "edges": edges}
    finally:
        conn.close()


def delete_memory_node(node_id: int) -> None:
    """Delete a memory graph node and its connected edges."""
    conn = get_connection()
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM memory_nodes WHERE id = ?", (node_id,))
        conn.commit()
    finally:
        conn.close()
