"""Outreach sequence engine and Postal HTTP API adapter.

Upstream repo: https://github.com/postalserver/postal (MIT)
Features:
- 3-step template rendering with `{first_name}`, `{handle}`, `{recent_video}`, `{product}`
- Mandatory CAN-SPAM footer (real sender identity, physical address, one-click unsubscribe link)
- Send window calculation & daily cap per mailbox enforcement
- Auto-stop on reply and suppression for unsubscribed creators
- Postal HTTP API delivery (`POST {POSTAL_URL}/api/v1/send/message` with `X-Server-API-Key`)
  when live keys are configured; otherwise writes to local Dry-Run Outbox (NEVER sends in demo).
"""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import Settings, get_settings
from app.db import utc_now_iso

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def _safe_render(template: str, variables: dict[str, str]) -> str:
    """Replace known {var} tokens without crashing on stray braces or unknown placeholders."""
    return _PLACEHOLDER_RE.sub(lambda m: variables.get(m.group(1), m.group(0)), template)


def build_canspam_footer(unsubscribe_token: str, settings: Settings | None = None) -> str:
    cfg = settings or get_settings()
    unsub_url = f"{cfg.app_base_url.rstrip('/')}/api/unsubscribe/{unsubscribe_token}"
    return (
        "\n\n---\n"
        f"Sent by {cfg.sender_name}\n"
        f"{cfg.sender_physical_address}\n"
        f"Don't want creator gifting outreach from us? Unsubscribe in one click: {unsub_url}"
    )


def render_template_step(
    subject_template: str,
    body_template: str,
    creator: dict[str, Any],
    recent_video_title: str,
    product_name: str,
    settings: Settings | None = None,
) -> tuple[str, str]:
    cfg = settings or get_settings()
    variables = {
        "first_name": str(creator.get("first_name") or creator.get("display_name") or "there"),
        "handle": f"@{str(creator.get('handle', '')).lstrip('@')}",
        "recent_video": str(recent_video_title or "your recent video"),
        "product": str(product_name or cfg.default_brand_product),
    }
    subject = _safe_render(subject_template, variables).strip()
    body_core = _safe_render(body_template, variables).strip()
    footer = build_canspam_footer(str(creator.get("unsubscribe_token", "demo-token")), cfg)
    return subject, f"{body_core}{footer}"


def compute_scheduled_timestamp(
    delay_days: int,
    send_window_start: str = "09:00",
    send_window_end: str = "17:00",
    now: datetime | None = None,
) -> str:
    """Compute a timestamp inside the configured send window (`HH:MM`–`HH:MM` UTC)."""
    base = (now or datetime.now(timezone.utc)) + timedelta(days=max(0, delay_days))
    try:
        sh, sm = (int(x) for x in send_window_start.split(":", 1))
        eh, em = (int(x) for x in send_window_end.split(":", 1))
        if not (0 <= sh <= 23 and 0 <= sm <= 59 and 0 <= eh <= 23 and 0 <= em <= 59):
            raise ValueError("Out of range")
    except Exception:
        sh, sm, eh, em = 9, 0, 17, 0

    window_start = base.replace(hour=sh, minute=sm, second=0, microsecond=0)
    window_end = base.replace(hour=eh, minute=em, second=0, microsecond=0)

    if base < window_start:
        scheduled = window_start
    elif base > window_end:
        scheduled = (base + timedelta(days=1)).replace(hour=sh, minute=sm, second=0, microsecond=0)
    else:
        scheduled = base.replace(microsecond=0)
    return scheduled.isoformat()


def count_sent_today(conn: sqlite3.Connection, from_email: str) -> int:
    today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    row = conn.execute(
        """
        SELECT COUNT(*) AS cnt
        FROM outbox_messages
        WHERE from_email = ?
          AND status IN ('sent', 'dry_run')
          AND substr(COALESCE(sent_at, created_at), 1, 10) = ?
        """,
        (from_email, today_prefix),
    ).fetchone()
    return int(row["cnt"] if row else 0)


def _is_example_email(email: str) -> bool:
    domain = email.lower().rsplit("@", 1)[-1] if "@" in email else ""
    return domain in ("example.com", "example.org", "example.net") or domain.endswith(
        (".example.com", ".example.org", ".example.net")
    )


def send_via_postal(
    to_email: str,
    subject: str,
    body_text: str,
    unsubscribe_token: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Send an outreach message via Postal HTTP API or record to Dry-Run Outbox.

    Safety guard: NEVER sends externally when in demo mode, when Postal is unconfigured,
    or when the recipient is an RFC 2606 example.* address.
    """
    cfg = settings or get_settings()
    if cfg.is_demo or not (cfg.postal_url and cfg.postal_api_key) or _is_example_email(to_email):
        return {
            "status": "dry_run",
            "provider": "dry_run_outbox",
            "provider_message_id": None,
            "sent_at": utc_now_iso(),
            "message": "Recorded in local Dry-Run Outbox (no external email sent).",
        }

    endpoint = f"{cfg.postal_url.rstrip('/')}/api/v1/send/message"
    unsub_url = f"{cfg.app_base_url.rstrip('/')}/api/unsubscribe/{unsubscribe_token}"
    payload = {
        "to": [to_email],
        "from": f"{cfg.sender_name} <{cfg.sender_email}>",
        "subject": subject,
        "plain_body": body_text,
        "headers": {
            "List-Unsubscribe": f"<{unsub_url}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        },
    }
    headers = {
        "X-Server-API-Key": cfg.postal_api_key,
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=12.0) as client:
        resp = client.post(endpoint, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    msg_id = str(data.get("data", {}).get("message_id") or data.get("message_id") or "postal-sent")
    return {
        "status": "sent",
        "provider": "postal",
        "provider_message_id": msg_id,
        "sent_at": utc_now_iso(),
        "message": f"Dispatched via Postal (message_id={msg_id}).",
    }
