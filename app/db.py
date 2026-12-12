"""Thin data-access layer backed by SQLite (swappable to Postgres via DATABASE_URL).

Architecture note:
All SQL queries live in this module or use ANSI SQL parameterized queries via `get_db()`.
To migrate to Postgres (e.g., Neon, Supabase, or Railway Postgres) at scale, replace the
sqlite3 connection factory with an asyncpg/psycopg connection pool reading `DATABASE_URL`
and swap `?` placeholders for `%s`/`$1`.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import get_settings

PIPELINE_STAGES = ["found", "contacted", "replied", "agreed", "seeded", "posted"]
EMAIL_STATUSES = ["safe", "risky", "invalid", "unknown"]
PLATFORMS = ["youtube", "tiktok", "instagram"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS creators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    handle TEXT NOT NULL,
    display_name TEXT NOT NULL,
    first_name TEXT NOT NULL,
    profile_url TEXT NOT NULL,
    avatar_seed TEXT NOT NULL DEFAULT '',
    niche TEXT NOT NULL DEFAULT 'waterproof-jewelry',
    country_guess TEXT NOT NULL DEFAULT 'US',
    followers INTEGER NOT NULL DEFAULT 0,
    avg_views INTEGER NOT NULL DEFAULT 0,
    engagement_rate REAL NOT NULL DEFAULT 0.0,
    view_follower_ratio REAL NOT NULL DEFAULT 0.0,
    bio TEXT NOT NULL DEFAULT '',
    links_json TEXT NOT NULL DEFAULT '[]',
    email TEXT DEFAULT NULL,
    email_source TEXT DEFAULT NULL,
    email_status TEXT NOT NULL DEFAULT 'unknown',
    email_verification_json TEXT NOT NULL DEFAULT '{}',
    score REAL NOT NULL DEFAULT 0.0,
    score_breakdown_json TEXT NOT NULL DEFAULT '{}',
    brand_safety_status TEXT NOT NULL DEFAULT 'safe',
    brand_safety_flags_json TEXT NOT NULL DEFAULT '[]',
    stage TEXT NOT NULL DEFAULT 'found',
    krayin_lead_id TEXT DEFAULT NULL,
    krayin_synced_at TEXT DEFAULT NULL,
    discount_code TEXT DEFAULT NULL,
    attributed_views INTEGER NOT NULL DEFAULT 0,
    attributed_orders INTEGER NOT NULL DEFAULT 0,
    attributed_revenue REAL NOT NULL DEFAULT 0.0,
    seeding_cost REAL NOT NULL DEFAULT 0.0,
    unsubscribed INTEGER NOT NULL DEFAULT 0,
    unsubscribe_token TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(platform, handle)
);

CREATE INDEX IF NOT EXISTS idx_creators_platform ON creators(platform);
CREATE INDEX IF NOT EXISTS idx_creators_stage ON creators(stage);
CREATE INDEX IF NOT EXISTS idx_creators_score ON creators(score DESC);
CREATE INDEX IF NOT EXISTS idx_creators_email_status ON creators(email_status);
CREATE INDEX IF NOT EXISTS idx_creators_niche ON creators(niche);
CREATE INDEX IF NOT EXISTS idx_creators_unsub_token ON creators(unsubscribe_token);

CREATE TABLE IF NOT EXISTS creator_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creator_id INTEGER NOT NULL REFERENCES creators(id) ON DELETE CASCADE,
    external_id TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    caption TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    views INTEGER NOT NULL DEFAULT 0,
    likes INTEGER NOT NULL DEFAULT 0,
    comments INTEGER NOT NULL DEFAULT 0,
    published_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_posts_creator ON creator_posts(creator_id);

CREATE TABLE IF NOT EXISTS discovery_cache (
    cache_key TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS discovery_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    keywords_json TEXT NOT NULL,
    min_followers INTEGER NOT NULL DEFAULT 0,
    max_followers INTEGER NOT NULL DEFAULT 10000000,
    status TEXT NOT NULL DEFAULT 'completed',
    mode TEXT NOT NULL DEFAULT 'demo',
    found_count INTEGER NOT NULL DEFAULT 0,
    new_count INTEGER NOT NULL DEFAULT 0,
    cached INTEGER NOT NULL DEFAULT 0,
    message TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    completed_at TEXT DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS sequences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    product_name TEXT NOT NULL DEFAULT '',
    steps_json TEXT NOT NULL,
    send_window_start TEXT NOT NULL DEFAULT '09:00',
    send_window_end TEXT NOT NULL DEFAULT '17:00',
    daily_cap INTEGER NOT NULL DEFAULT 40,
    auto_stop_on_reply INTEGER NOT NULL DEFAULT 1,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sequence_enrollments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sequence_id INTEGER NOT NULL REFERENCES sequences(id) ON DELETE CASCADE,
    creator_id INTEGER NOT NULL REFERENCES creators(id) ON DELETE CASCADE,
    current_step INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'active',
    stop_reason TEXT DEFAULT NULL,
    enrolled_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(sequence_id, creator_id)
);

CREATE TABLE IF NOT EXISTS outbox_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creator_id INTEGER NOT NULL REFERENCES creators(id) ON DELETE CASCADE,
    sequence_id INTEGER DEFAULT NULL REFERENCES sequences(id) ON DELETE SET NULL,
    enrollment_id INTEGER DEFAULT NULL REFERENCES sequence_enrollments(id) ON DELETE SET NULL,
    step_number INTEGER NOT NULL DEFAULT 1,
    to_email TEXT NOT NULL,
    from_email TEXT NOT NULL,
    subject TEXT NOT NULL,
    body_text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'dry_run',
    provider TEXT NOT NULL DEFAULT 'dry_run_outbox',
    provider_message_id TEXT DEFAULT NULL,
    scheduled_for TEXT NOT NULL,
    sent_at TEXT DEFAULT NULL,
    replied_at TEXT DEFAULT NULL,
    reply_snippet TEXT DEFAULT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_outbox_creator ON outbox_messages(creator_id);
CREATE INDEX IF NOT EXISTS idx_outbox_status ON outbox_messages(status);

CREATE TABLE IF NOT EXISTS seeding_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creator_id INTEGER NOT NULL REFERENCES creators(id) ON DELETE CASCADE,
    product_name TEXT NOT NULL,
    sku TEXT NOT NULL DEFAULT 'SLM-ROPE-18K-SET',
    estimated_cogs REAL NOT NULL DEFAULT 28.0,
    shipping_address_status TEXT NOT NULL DEFAULT 'pending_creator_confirmation',
    status TEXT NOT NULL DEFAULT 'pending_approval',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_seeding_creator ON seeding_requests(creator_id);

CREATE TABLE IF NOT EXISTS timeline_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creator_id INTEGER NOT NULL REFERENCES creators(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_timeline_creator ON timeline_events(creator_id);
"""


def get_db_path(db_path: Path | None = None) -> Path:
    path = db_path or get_settings().sqlite_path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = get_db_path(db_path)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def get_db(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    with get_db(db_path) as conn:
        conn.executescript(SCHEMA_SQL)


def log_timeline_event(
    conn: sqlite3.Connection,
    creator_id: int,
    event_type: str,
    summary: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO timeline_events (creator_id, event_type, summary, metadata_json, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (creator_id, event_type, summary, json.dumps(metadata or {}), utc_now_iso()),
    )


def row_to_creator(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["links"] = json.loads(d.pop("links_json", "[]") or "[]")
    d["email_verification"] = json.loads(d.pop("email_verification_json", "{}") or "{}")
    d["score_breakdown"] = json.loads(d.pop("score_breakdown_json", "{}") or "{}")
    d["brand_safety_flags"] = json.loads(d.pop("brand_safety_flags_json", "[]") or "[]")
    d["unsubscribed"] = bool(d.get("unsubscribed", 0))
    d["is_demo"] = bool(d.get("is_demo", 1))
    return d


def row_to_sequence(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["steps"] = json.loads(d.pop("steps_json", "[]") or "[]")
    d["auto_stop_on_reply"] = bool(d.get("auto_stop_on_reply", 1))
    d["active"] = bool(d.get("active", 1))
    return d
