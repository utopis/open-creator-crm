"""Krayin CRM REST API adapter & webhook handler.

Upstream repo: https://github.com/krayin/laravel-crm (MIT)
- `sync_to_crm()`: creates or updates a lead in Krayin with creator tags & stage when
  `KRAYIN_URL` and `KRAYIN_TOKEN` are set. Otherwise records a local pipeline sync.
- `map_krayin_stage()`: maps remote Krayin stage names to local creator pipeline stages.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.config import Settings, get_settings
from app.db import PIPELINE_STAGES, utc_now_iso

STAGE_ALIASES: dict[str, str] = {
    "new": "found",
    "lead": "found",
    "found": "found",
    "outreach": "contacted",
    "contacted": "contacted",
    "follow_up": "contacted",
    "replied": "replied",
    "interested": "replied",
    "negotiation": "replied",
    "agreed": "agreed",
    "won": "agreed",
    "seeded": "seeded",
    "shipped": "seeded",
    "posted": "posted",
    "live": "posted",
    "completed": "posted",
}


def map_krayin_stage(raw_stage: str) -> str:
    cleaned = (raw_stage or "").strip().lower().replace(" ", "_").replace("-", "_")
    mapped = STAGE_ALIASES.get(cleaned, cleaned)
    return mapped if mapped in PIPELINE_STAGES else "found"


def sync_to_crm(creator: dict[str, Any], settings: Settings | None = None) -> dict[str, Any]:
    """Push or update a creator lead in Krayin CRM via its REST API."""
    cfg = settings or get_settings()
    tags = [
        f"platform:{creator.get('platform', 'unknown')}",
        f"niche:{creator.get('niche', 'general')}",
        f"stage:{creator.get('stage', 'found')}",
        f"score:{int(round(float(creator.get('score', 0))))}",
    ]
    payload = {
        "title": f"{creator.get('display_name')} (@{creator.get('handle')}) — Creator Seeding",
        "description": (
            f"Platform: {creator.get('platform')} | Followers: {creator.get('followers'):,} | "
            f"ER: {creator.get('engagement_rate')}% | Score: {creator.get('score')}/100 | "
            f"Profile: {creator.get('profile_url')}"
        ),
        "lead_value": round(max(500.0, float(creator.get("followers", 0)) * 0.04), 2),
        "status": 1,
        "stage": creator.get("stage", "found"),
        "tags": tags,
        "person": {
            "name": creator.get("display_name") or creator.get("handle"),
            "emails": [{"value": creator.get("email"), "label": "work"}] if creator.get("email") else [],
        },
        "external_creator_id": creator.get("id"),
    }

    if not (cfg.krayin_url and cfg.krayin_token) or cfg.is_demo:
        existing_id = creator.get("krayin_lead_id") or f"local-lead-{creator.get('id')}"
        return {
            "synced": True,
            "mode": "local_pipeline",
            "lead_id": str(existing_id),
            "synced_at": utc_now_iso(),
            "tags": tags,
            "message": "Saved in built-in pipeline (set KRAYIN_URL + KRAYIN_TOKEN in Settings to push live to Krayin CRM).",
        }

    headers = {
        "Authorization": f"Bearer {cfg.krayin_token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    base = cfg.krayin_url.rstrip("/")
    existing_lead_id = creator.get("krayin_lead_id")
    is_remote_id = bool(existing_lead_id and not str(existing_lead_id).startswith("local-"))

    with httpx.Client(timeout=10.0) as client:
        if is_remote_id:
            resp = client.put(f"{base}/api/v1/leads/{existing_lead_id}", json=payload, headers=headers)
        else:
            resp = client.post(f"{base}/api/v1/leads", json=payload, headers=headers)
        resp.raise_for_status()
        body = resp.json()

    remote_id = str(body.get("data", {}).get("id") or body.get("id") or existing_lead_id or "krayin-synced")
    return {
        "synced": True,
        "mode": "live",
        "lead_id": remote_id,
        "synced_at": utc_now_iso(),
        "tags": tags,
        "message": f"Synced creator lead #{remote_id} to Krayin CRM.",
    }
