import os
import sqlite3
import time
import secrets
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

import config


@contextmanager
def get_conn():
    d = os.path.dirname(config.DB_PATH)
    if d:
        os.makedirs(d, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def init_db() -> None:
    with get_conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS api_keys (
                key            TEXT PRIMARY KEY,
                owner          TEXT NOT NULL,
                plan           TEXT NOT NULL DEFAULT 'basic',
                daily_limit    INTEGER NOT NULL DEFAULT 1000,
                expires_at     REAL,
                active         INTEGER NOT NULL DEFAULT 1,
                created_at     REAL NOT NULL,
                total_requests INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS usage (
                key   TEXT NOT NULL,
                day   TEXT NOT NULL,
                count INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (key, day)
            );
            """
        )
        for k in config.BOOTSTRAP_KEYS:
            c.execute(
                "INSERT OR IGNORE INTO api_keys (key, owner, plan, daily_limit, expires_at, active, created_at) "
                "VALUES (?, 'owner', 'unlimited', 0, NULL, 1, ?)",
                (k, time.time()),
            )


def generate_key() -> str:
    return "ZAD-" + secrets.token_hex(12).upper()


def create_key(owner: str, plan: str, daily_limit: int, days: Optional[int], custom_key: Optional[str] = None) -> dict:
    key = custom_key or generate_key()
    expires = time.time() + days * 86400 if days else None
    with get_conn() as c:
        c.execute(
            "INSERT INTO api_keys (key, owner, plan, daily_limit, expires_at, active, created_at) VALUES (?,?,?,?,?,1,?)",
            (key, owner, plan, daily_limit, expires, time.time()),
        )
    return get_key(key)


def get_key(key: str) -> Optional[dict]:
    with get_conn() as c:
        row = c.execute("SELECT * FROM api_keys WHERE key = ?", (key,)).fetchone()
        if not row:
            return None
        used = c.execute("SELECT count FROM usage WHERE key = ? AND day = ?", (key, today())).fetchone()
        d = dict(row)
        d["used_today"] = used["count"] if used else 0
        return d


def list_keys() -> list[dict]:
    with get_conn() as c:
        rows = c.execute(
            "SELECT k.*, COALESCE(u.count, 0) AS used_today FROM api_keys k "
            "LEFT JOIN usage u ON u.key = k.key AND u.day = ? ORDER BY k.created_at DESC",
            (today(),),
        ).fetchall()
        return [dict(r) for r in rows]


def set_active(key: str, active: bool) -> bool:
    with get_conn() as c:
        cur = c.execute("UPDATE api_keys SET active = ? WHERE key = ?", (1 if active else 0, key))
        return cur.rowcount > 0


def extend_key(key: str, days: int) -> bool:
    with get_conn() as c:
        row = c.execute("SELECT expires_at FROM api_keys WHERE key = ?", (key,)).fetchone()
        if not row:
            return False
        base = max(row["expires_at"] or time.time(), time.time())
        c.execute("UPDATE api_keys SET expires_at = ? WHERE key = ?", (base + days * 86400, key))
        return True


def update_limit(key: str, daily_limit: int) -> bool:
    with get_conn() as c:
        cur = c.execute("UPDATE api_keys SET daily_limit = ? WHERE key = ?", (daily_limit, key))
        return cur.rowcount > 0


def delete_key(key: str) -> bool:
    with get_conn() as c:
        c.execute("DELETE FROM usage WHERE key = ?", (key,))
        cur = c.execute("DELETE FROM api_keys WHERE key = ?", (key,))
        return cur.rowcount > 0


def hit(key: str) -> None:
    with get_conn() as c:
        c.execute(
            "INSERT INTO usage (key, day, count) VALUES (?, ?, 1) "
            "ON CONFLICT(key, day) DO UPDATE SET count = count + 1",
            (key, today()),
        )
        c.execute("UPDATE api_keys SET total_requests = total_requests + 1 WHERE key = ?", (key,))


def stats() -> dict:
    with get_conn() as c:
        total = c.execute("SELECT COUNT(*) n FROM api_keys").fetchone()["n"]
        active = c.execute(
            "SELECT COUNT(*) n FROM api_keys WHERE active = 1 AND (expires_at IS NULL OR expires_at > ?)",
            (time.time(),),
        ).fetchone()["n"]
        today_req = c.execute("SELECT COALESCE(SUM(count),0) n FROM usage WHERE day = ?", (today(),)).fetchone()["n"]
        all_req = c.execute("SELECT COALESCE(SUM(total_requests),0) n FROM api_keys").fetchone()["n"]
    return {"total_keys": total, "active_keys": active, "requests_today": today_req, "requests_total": all_req}
