"""SQLite WAL state store for Creator Studio OS (`data/studio.db`).

Replaces static browser-only localStorage persistence with real ACID storage
seeded idempotently from the existing repository JSON files (`data/*.json`).
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MEDIA_DIR = ROOT / "media"
DB_PATH = DATA_DIR / "studio.db"
REGISTRY_PATH = ROOT / "references" / "registry.json"

_LOCK = threading.RLock()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today_iso() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=15000;")
    return conn


def init_db() -> None:
    """Create schema and idempotently seed from existing repo JSON files."""
    with _LOCK:
        conn = _connect()
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS kv_state (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS episodes (
                    id TEXT PRIMARY KEY,
                    data_json TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    approval_status TEXT NOT NULL DEFAULT 'pending',
                    scheduled_for TEXT,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    target_id TEXT,
                    status TEXT NOT NULL,
                    progress INTEGER NOT NULL DEFAULT 0,
                    message TEXT NOT NULL DEFAULT '',
                    logs_json TEXT NOT NULL DEFAULT '[]',
                    result_json TEXT,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ping_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    comment_id TEXT,
                    comment_text TEXT NOT NULL,
                    matched_keyword TEXT,
                    public_reply TEXT,
                    dm_message TEXT,
                    mode TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS publish_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    episode_id TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    status TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    detail TEXT,
                    created_at TEXT NOT NULL
                );
            """)

            # Seed KV docs only if missing
            seed_map = {
                "channel": (DATA_DIR / "pipeline.json", lambda d: d.get("channel", {})),
                "brain": (DATA_DIR / "brain.json", lambda d: d),
                "autopilot": (DATA_DIR / "autopilot.json", lambda d: d),
                "carousels": (DATA_DIR / "carousels.json", lambda d: d),
                "ping": (DATA_DIR / "ping.json", lambda d: d),
                "clip_queue": (DATA_DIR / "clip_queue.json", lambda d: d),
                "research_radar": (DATA_DIR / "research_radar.json", lambda d: d),
                "analytics_log": (DATA_DIR / "analytics_log.json", lambda d: d),
                "registry": (REGISTRY_PATH, lambda d: d),
            }
            for key, (path, picker) in seed_map.items():
                row = conn.execute("SELECT 1 FROM kv_state WHERE key=?", (key,)).fetchone()
                if not row and path.exists():
                    val = picker(json.loads(path.read_text(encoding="utf-8")))
                    conn.execute(
                        "INSERT INTO kv_state(key, value_json, updated_at) VALUES (?, ?, ?)",
                        (key, json.dumps(val, ensure_ascii=False), now_iso()),
                    )

            # Seed episodes only if table is empty
            ep_count = conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
            pipe_path = DATA_DIR / "pipeline.json"
            if ep_count == 0 and pipe_path.exists():
                pipe = json.loads(pipe_path.read_text(encoding="utf-8"))
                for ep in pipe.get("episodes", []):
                    _upsert_episode_conn(conn, ep)

            conn.commit()
        finally:
            conn.close()


def _upsert_episode_conn(conn: sqlite3.Connection, ep: dict[str, Any]) -> None:
    app_status = (ep.get("approval") or {}).get("status", "pending")
    conn.execute(
        """
        INSERT INTO episodes(id, data_json, stage, mode, approval_status, scheduled_for, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            data_json=excluded.data_json,
            stage=excluded.stage,
            mode=excluded.mode,
            approval_status=excluded.approval_status,
            scheduled_for=excluded.scheduled_for,
            updated_at=excluded.updated_at
        """,
        (
            ep["id"],
            json.dumps(ep, ensure_ascii=False),
            ep.get("stage", "IDEA"),
            ep.get("mode", "talking-head"),
            app_status,
            ep.get("scheduled_for"),
            now_iso(),
        ),
    )


def get_kv(key: str, default: Any = None) -> Any:
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT value_json FROM kv_state WHERE key=?", (key,)).fetchone()
            return json.loads(row["value_json"]) if row else default
        finally:
            conn.close()


def set_kv(key: str, value: Any) -> Any:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO kv_state(key, value_json, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at
                """,
                (key, json.dumps(value, ensure_ascii=False), now_iso()),
            )
            conn.commit()
            return value
        finally:
            conn.close()


def list_episodes() -> list[dict[str, Any]]:
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute("SELECT data_json FROM episodes ORDER BY updated_at DESC, id DESC").fetchall()
            return [json.loads(r["data_json"]) for r in rows]
        finally:
            conn.close()


def get_episode(ep_id: str) -> dict[str, Any] | None:
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT data_json FROM episodes WHERE id=?", (ep_id,)).fetchone()
            return json.loads(row["data_json"]) if row else None
        finally:
            conn.close()


def upsert_episode(ep: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        conn = _connect()
        try:
            _upsert_episode_conn(conn, ep)
            conn.commit()
            return ep
        finally:
            conn.close()


def next_episode_id(prefix: str = "ep") -> str:
    eps = list_episodes()
    nums = []
    for e in eps:
        eid = e.get("id", "")
        if eid.startswith(prefix) and eid[len(prefix):].isdigit():
            nums.append(int(eid[len(prefix):]))
    nxt = (max(nums) + 1) if nums else 1
    return f"{prefix}{nxt:03d}"


def create_job(job_id: str, job_type: str, target_id: str | None = None, message: str = "Queued") -> dict[str, Any]:
    ts = now_iso()
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO jobs(id, type, target_id, status, progress, message, logs_json, created_at, updated_at)
                VALUES (?, ?, ?, 'queued', 0, ?, ?, ?, ?)
                """,
                (job_id, job_type, target_id, message, json.dumps([f"[{ts}] {message}"]), ts, ts),
            )
            conn.commit()
        finally:
            conn.close()
    return get_job(job_id) or {}


def update_job(
    job_id: str,
    *,
    status: str | None = None,
    progress: int | None = None,
    message: str | None = None,
    log_line: str | None = None,
    result: Any = None,
    error: str | None = None,
) -> dict[str, Any] | None:
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                return None
            logs = json.loads(row["logs_json"] or "[]")
            if log_line:
                logs.append(f"[{now_iso()[11:19]}] {log_line}")
                logs = logs[-120:]
            conn.execute(
                """
                UPDATE jobs SET
                    status=?, progress=?, message=?, logs_json=?, result_json=?, error=?, updated_at=?
                WHERE id=?
                """,
                (
                    status if status is not None else row["status"],
                    progress if progress is not None else row["progress"],
                    message if message is not None else row["message"],
                    json.dumps(logs, ensure_ascii=False),
                    json.dumps(result, ensure_ascii=False) if result is not None else row["result_json"],
                    error if error is not None else row["error"],
                    now_iso(),
                    job_id,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return get_job(job_id)


def get_job(job_id: str) -> dict[str, Any] | None:
    with _LOCK:
        conn = _connect()
        try:
            r = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not r:
                return None
            return {
                "id": r["id"],
                "type": r["type"],
                "target_id": r["target_id"],
                "status": r["status"],
                "progress": r["progress"],
                "message": r["message"],
                "logs": json.loads(r["logs_json"] or "[]"),
                "result": json.loads(r["result_json"]) if r["result_json"] else None,
                "error": r["error"],
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
        finally:
            conn.close()


def list_jobs(limit: int = 30) -> list[dict[str, Any]]:
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute("SELECT id FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            return [j for r in rows if (j := get_job(r["id"]))]
        finally:
            conn.close()


def log_ping(event_type: str, comment_id: str, comment_text: str, matched_keyword: str | None,
             public_reply: str | None, dm_message: str | None, mode: str) -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO ping_logs(event_type, comment_id, comment_text, matched_keyword,
                                      public_reply, dm_message, mode, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (event_type, comment_id, comment_text, matched_keyword, public_reply, dm_message, mode, now_iso()),
            )
            conn.commit()
        finally:
            conn.close()


def list_ping_logs(limit: int = 40) -> list[dict[str, Any]]:
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute("SELECT * FROM ping_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def log_publish(episode_id: str, platform: str, status: str, mode: str, detail: str) -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO publish_logs(episode_id, platform, status, mode, detail, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (episode_id, platform, status, mode, detail, now_iso()),
            )
            conn.commit()
        finally:
            conn.close()


def list_publish_logs(limit: int = 30) -> list[dict[str, Any]]:
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute("SELECT * FROM publish_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def export_bundle_dict() -> dict[str, Any]:
    """Export SQLite state in exact `data/*.json` format for git/Pages backup."""
    return {
        "pipeline.json": {
            "schema_version": 2,
            "channel": get_kv("channel", {}),
            "updated_at": today_iso(),
            "episodes": list_episodes(),
        },
        "brain.json": get_kv("brain", {}),
        "autopilot.json": get_kv("autopilot", {}),
        "carousels.json": get_kv("carousels", {}),
        "ping.json": get_kv("ping", {}),
        "clip_queue.json": get_kv("clip_queue", {}),
        "research_radar.json": get_kv("research_radar", {}),
        "analytics_log.json": get_kv("analytics_log", {}),
    }
