"""Open Creator CRM — FastAPI backend & SPA server."""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import Body, FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.adapters.discover_instagram import discover_instagram_profiles
from app.adapters.discover_tiktok import discover_tiktok_creators
from app.adapters.discover_youtube import discover_youtube_channels
from app.adapters.email_verifier import extract_contacts, verify_email
from app.adapters.krayin_crm import map_krayin_stage, sync_to_crm
from app.adapters.postal_outreach import (
    compute_scheduled_timestamp,
    count_sent_today,
    render_template_step,
    send_via_postal,
)
from app.adapters.scoring import score_creator
from app.config import (
    BASE_DIR,
    get_integrations_status,
    get_masked_env_entries,
    get_settings,
    save_env_updates,
    validate_env_updates,
)
from app.db import (
    PIPELINE_STAGES,
    get_db,
    init_db,
    log_timeline_event,
    row_to_creator,
    row_to_sequence,
    utc_now_iso,
)
from app.models import (
    CreatorCreate,
    CreatorUpdate,
    DiscoverRequest,
    KrayinWebhookPayload,
    OutboxReplyRequest,
    SeedingCreateRequest,
    SeedingUpdateRequest,
    SequenceCreate,
    SequenceEnrollRequest,
    SequencePreviewRequest,
    SequenceUpdate,
    SettingsSaveRequest,
)
from app.seed import ensure_seeded_if_empty, seed_demo_data

WEB_DIST_DIR = BASE_DIR / "web" / "dist"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    ensure_seeded_if_empty()
    yield


app = FastAPI(
    title="Open Creator CRM — Discovery, Contacts & Seeding Outreach",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _csv_response(rows: list[dict[str, Any]], fieldnames: list[str], filename: str) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _upsert_discovered_creator(conn, item: dict[str, Any], cfg) -> tuple[int, bool]:
    """Insert or update a discovered creator, run contact extraction + scoring."""
    now = utc_now_iso()
    platform = item["platform"]
    handle = item["handle"].lstrip("@").strip()
    posts = item.get("posts") or []

    # Extract contacts from bio & links if email missing
    extracted = extract_contacts(bio=item.get("bio", ""), links=item.get("links") or [])
    email = item.get("email") or extracted.get("primary_email")
    email_source = item.get("email_source") or extracted.get("source")
    links = extracted.get("links") or item.get("links") or []

    verif = verify_email(email, settings=cfg) if email else {
        "email": None,
        "status": "unknown",
        "provider": "none",
        "syntax_valid": False,
        "mx_found": False,
        "disposable": False,
        "role_account": False,
        "details": "No email found in bio or links.",
    }

    scoring_input = {
        **item,
        "email": email,
        "email_status": verif["status"],
    }
    scored = score_creator(scoring_input, posts=posts, settings=cfg)

    existing = conn.execute(
        "SELECT id, email, email_status, email_source, email_verification_json FROM creators WHERE platform = ? AND handle = ?",
        (platform, handle),
    ).fetchone()

    if existing:
        cid = int(existing["id"])
        final_email = email if email else existing["email"]
        if email and email != existing["email"]:
            final_email_source = email_source
            final_email_status = verif["status"]
            final_email_verif = json.dumps(verif)
        else:
            final_email_source = existing["email_source"] or email_source
            final_email_status = existing["email_status"]
            final_email_verif = existing["email_verification_json"]

        display_name_upd = (item.get("display_name") or "").strip() or handle
        first_name_upd = (item.get("first_name") or "").strip() or (display_name_upd.split() or [handle])[0]

        conn.execute(
            """
            UPDATE creators
            SET display_name = ?, first_name = ?, niche = ?,
                followers = ?, avg_views = ?, engagement_rate = ?, view_follower_ratio = ?,
                bio = ?, links_json = ?, email = ?, email_source = ?, email_status = ?,
                email_verification_json = ?, score = ?, score_breakdown_json = ?,
                brand_safety_status = ?, brand_safety_flags_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                display_name_upd,
                first_name_upd,
                item.get("niche") or "waterproof-jewelry",
                int(item.get("followers", 0)),
                int(item.get("avg_views", 0)),
                float(item.get("engagement_rate", 0.0)),
                float(scored["view_follower_ratio"]),
                item.get("bio", ""),
                json.dumps(links),
                final_email,
                final_email_source,
                final_email_status,
                final_email_verif,
                float(scored["score"]),
                json.dumps(scored["breakdown"]),
                scored["brand_safety_status"],
                json.dumps(scored["brand_safety_flags"]),
                now,
                cid,
            ),
        )
        return cid, False

    unsub_token = hashlib.sha256(f"{platform}:{handle}:{secrets.token_hex(8)}".encode()).hexdigest()[:24]
    display_name = (item.get("display_name") or "").strip() or handle
    name_parts = display_name.split()
    first_name = (item.get("first_name") or "").strip() or (name_parts[0] if name_parts else handle)
    avatar_seed = "".join(w[0].upper() for w in name_parts[:2]) or handle[:2].upper()

    cur = conn.execute(
        """
        INSERT INTO creators (
            platform, handle, display_name, first_name, profile_url, avatar_seed,
            niche, country_guess, followers, avg_views, engagement_rate, view_follower_ratio,
            bio, links_json, email, email_source, email_status, email_verification_json,
            score, score_breakdown_json, brand_safety_status, brand_safety_flags_json,
            stage, unsubscribe_token, is_demo, created_at, updated_at
        ) VALUES (
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?,
            'found', ?, ?, ?, ?
        )
        """,
        (
            platform,
            handle,
            display_name,
            first_name,
            item.get("profile_url") or f"https://{platform}.com/@{handle}",
            avatar_seed,
            item.get("niche") or "waterproof-jewelry",
            item.get("country_guess") or "US",
            int(item.get("followers", 0)),
            int(item.get("avg_views", 0)),
            float(item.get("engagement_rate", 0.0)),
            float(scored["view_follower_ratio"]),
            item.get("bio", ""),
            json.dumps(links),
            email,
            email_source,
            verif["status"],
            json.dumps(verif),
            float(scored["score"]),
            json.dumps(scored["breakdown"]),
            scored["brand_safety_status"],
            json.dumps(scored["brand_safety_flags"]),
            unsub_token,
            1 if item.get("is_demo", cfg.is_demo) else 0,
            now,
            now,
        ),
    )
    cid = int(cur.lastrowid)

    for p in posts[:10]:
        conn.execute(
            """
            INSERT INTO creator_posts (
                creator_id, external_id, title, caption, url, views, likes, comments, published_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cid,
                p.get("external_id", ""),
                p.get("title", "Recent post"),
                p.get("caption", ""),
                p.get("url", ""),
                int(p.get("views", 0)),
                int(p.get("likes", 0)),
                int(p.get("comments", 0)),
                p.get("published_at") or now,
            ),
        )

    log_timeline_event(
        conn,
        cid,
        "discovered",
        f"Discovered on {platform.title()} (score {scored['score']}/100, email: {verif['status']})",
        {"platform": platform, "score": scored["score"]},
    )
    return cid, True


# ── Health & Settings ───────────────────────────────────────────────────


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    cfg = get_settings()
    with get_db() as conn:
        creators_count = int(conn.execute("SELECT COUNT(*) AS c FROM creators").fetchone()["c"])
        demo_rows = int(conn.execute("SELECT COUNT(*) AS c FROM creators WHERE is_demo = 1").fetchone()["c"])

    # Consider mode "demo" if config says demo OR if all stored records are demo seed data
    effective_mode = "demo" if (cfg.is_demo or (creators_count > 0 and demo_rows == creators_count)) else "live"
    return {
        "status": "ok",
        "mode": effective_mode,
        "version": __version__,
        "port": cfg.port,
        "database": "sqlite" if cfg.database_url.startswith("sqlite") else "postgres",
        "creators_count": creators_count,
        "integrations": get_integrations_status(cfg),
    }


@app.get("/api/settings")
def get_settings_endpoint() -> dict[str, Any]:
    cfg = get_settings()
    return {
        "mode": cfg.mode,
        "integrations": get_integrations_status(cfg),
        "env_entries": get_masked_env_entries(),
        "compliance": {
            "can_spam_required_fields": [
                "Real sender identity (SENDER_NAME & SENDER_EMAIL)",
                "Valid physical postal address (SENDER_PHYSICAL_ADDRESS)",
                "One-click unsubscribe endpoint (/api/unsubscribe/:token)",
                "Never send cold outreach from primary brand domain",
            ],
            "gdpr_and_privacy": "Creator emails are personal data. Store minimally and purge immediately via the Delete Creator button or DELETE /api/creators/:id.",
            "scraping_limits": [
                "Instagram & TikTok actively block scraping; keep volumes low or use official APIs.",
                "YouTube Data API v3 has a 10,000 unit/day quota (search.list = 100 units); caching is enabled by default.",
                "Seeding creates manual-approval draft order requests only — no automated Shopify API calls.",
            ],
        },
    }


@app.post("/api/settings")
def update_settings_endpoint(payload: SettingsSaveRequest) -> dict[str, Any]:
    errors = validate_env_updates(payload.values)
    if errors:
        raise HTTPException(status_code=422, detail="; ".join(errors))
    saved_keys = save_env_updates(payload.values)
    cfg = get_settings()
    return {
        "status": "ok",
        "saved_keys": saved_keys,
        "mode": cfg.mode,
        "integrations": get_integrations_status(cfg),
        "env_entries": get_masked_env_entries(),
    }


@app.post("/api/demo/reset")
def reset_demo_endpoint() -> dict[str, Any]:
    summary = seed_demo_data(reset=True)
    return {"status": "ok", "summary": summary}


# ── Discovery ───────────────────────────────────────────────────────────


@app.post("/api/discover")
def discover_creators(payload: DiscoverRequest) -> dict[str, Any]:
    cfg = get_settings()
    now = utc_now_iso()
    cleaned_keywords = [k.strip() for k in payload.keywords if k.strip()]
    if not cleaned_keywords:
        raise HTTPException(status_code=400, detail="Provide at least one keyword, hashtag, or handle.")

    with get_db() as conn:
        try:
            if payload.platform == "youtube":
                res = discover_youtube_channels(
                    keywords=cleaned_keywords,
                    min_followers=payload.min_followers,
                    max_followers=payload.max_followers,
                    limit=payload.limit,
                    conn=conn,
                    settings=cfg,
                )
            elif payload.platform == "tiktok":
                res = discover_tiktok_creators(
                    keywords=cleaned_keywords,
                    min_followers=payload.min_followers,
                    max_followers=payload.max_followers,
                    limit=payload.limit,
                    conn=conn,
                    settings=cfg,
                )
            else:
                res = discover_instagram_profiles(
                    keywords=cleaned_keywords,
                    min_followers=payload.min_followers,
                    max_followers=payload.max_followers,
                    limit=payload.limit,
                    conn=conn,
                    settings=cfg,
                )
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Upstream {payload.platform} discovery failed: {exc}",
            ) from exc

        discovered_ids: list[int] = []
        new_count = 0
        for item in res["creators"]:
            cid, is_new = _upsert_discovered_creator(conn, item, cfg)
            discovered_ids.append(cid)
            if is_new:
                new_count += 1

        completed = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO discovery_jobs (
                platform, keywords_json, min_followers, max_followers,
                status, mode, found_count, new_count, cached, message, created_at, completed_at
            ) VALUES (?, ?, ?, ?, 'completed', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.platform,
                json.dumps(cleaned_keywords),
                payload.min_followers,
                payload.max_followers,
                res["mode"],
                len(res["creators"]),
                new_count,
                1 if res["cached"] else 0,
                res["message"],
                now,
                completed,
            ),
        )
        job_id = int(cur.lastrowid)

        creators_rows = []
        if discovered_ids:
            placeholders = ",".join("?" for _ in discovered_ids)
            creators_rows = [
                row_to_creator(r)
                for r in conn.execute(
                    f"SELECT * FROM creators WHERE id IN ({placeholders}) ORDER BY score DESC",
                    discovered_ids,
                ).fetchall()
            ]

    return {
        "job": {
            "id": job_id,
            "platform": payload.platform,
            "keywords": cleaned_keywords,
            "min_followers": payload.min_followers,
            "max_followers": payload.max_followers,
            "status": "completed",
            "mode": res["mode"],
            "found_count": len(res["creators"]),
            "new_count": new_count,
            "cached": bool(res["cached"]),
            "message": res["message"],
            "created_at": now,
            "completed_at": completed,
        },
        "creators": creators_rows,
    }


@app.get("/api/discover/jobs")
def list_discovery_jobs(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM discovery_jobs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    jobs = []
    for r in rows:
        d = dict(r)
        d["keywords"] = json.loads(d.pop("keywords_json", "[]") or "[]")
        d["cached"] = bool(d["cached"])
        jobs.append(d)
    return {"jobs": jobs}


# ── Creators CRUD, Search, Verification, Scoring, CRM Sync, GDPR Purge ──


def _query_creators(
    conn,
    platform: str | None = None,
    min_followers: int | None = None,
    max_followers: int | None = None,
    min_er: float | None = None,
    max_er: float | None = None,
    min_score: float | None = None,
    max_score: float | None = None,
    stage: str | None = None,
    email_status: str | None = None,
    niche: str | None = None,
    brand_safety: str | None = None,
    search: str | None = None,
    sort_by: str = "score",
    sort_dir: str = "desc",
    limit: int | None = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    where: list[str] = []
    params: list[Any] = []

    if platform and platform != "all":
        where.append("platform = ?")
        params.append(platform)
    if min_followers is not None:
        where.append("followers >= ?")
        params.append(min_followers)
    if max_followers is not None:
        where.append("followers <= ?")
        params.append(max_followers)
    if min_er is not None:
        where.append("engagement_rate >= ?")
        params.append(min_er)
    if max_er is not None:
        where.append("engagement_rate <= ?")
        params.append(max_er)
    if min_score is not None:
        where.append("score >= ?")
        params.append(min_score)
    if max_score is not None:
        where.append("score <= ?")
        params.append(max_score)
    if stage and stage != "all":
        where.append("stage = ?")
        params.append(stage)
    if email_status and email_status != "all":
        where.append("email_status = ?")
        params.append(email_status)
    if niche and niche != "all":
        where.append("niche = ?")
        params.append(niche)
    if brand_safety and brand_safety != "all":
        where.append("brand_safety_status = ?")
        params.append(brand_safety)
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        where.append(
            "(LOWER(handle) LIKE ? OR LOWER(display_name) LIKE ? OR LOWER(bio) LIKE ? OR LOWER(COALESCE(email,'')) LIKE ? OR LOWER(niche) LIKE ?)"
        )
        params.extend([q, q, q, q, q])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    allowed_sort = {
        "score": "score",
        "followers": "followers",
        "avg_views": "avg_views",
        "engagement_rate": "engagement_rate",
        "view_follower_ratio": "view_follower_ratio",
        "attributed_revenue": "attributed_revenue",
        "created_at": "created_at",
        "updated_at": "updated_at",
        "display_name": "display_name",
    }
    sort_col = allowed_sort.get(sort_by, "score")
    direction = "ASC" if sort_dir.lower() == "asc" else "DESC"

    total = int(conn.execute(f"SELECT COUNT(*) AS c FROM creators {where_sql}", params).fetchone()["c"])

    sql = f"SELECT * FROM creators {where_sql} ORDER BY {sort_col} {direction}, id DESC"
    exec_params = list(params)
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        exec_params.extend([limit, offset])

    rows = [row_to_creator(r) for r in conn.execute(sql, exec_params).fetchall()]
    return rows, total


@app.get("/api/creators")
def list_creators(
    platform: str | None = None,
    min_followers: int | None = Query(default=None, ge=0),
    max_followers: int | None = Query(default=None, ge=0),
    min_er: float | None = Query(default=None, ge=0.0),
    max_er: float | None = Query(default=None, ge=0.0),
    min_score: float | None = Query(default=None, ge=0.0, le=100.0),
    max_score: float | None = Query(default=None, ge=0.0, le=100.0),
    stage: str | None = None,
    email_status: str | None = None,
    niche: str | None = None,
    brand_safety: str | None = None,
    search: str | None = None,
    sort_by: str = "score",
    sort_dir: str = "desc",
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    format: Literal["json", "csv"] = Query(default="json"),
):
    with get_db() as conn:
        items, total = _query_creators(
            conn,
            platform=platform,
            min_followers=min_followers,
            max_followers=max_followers,
            min_er=min_er,
            max_er=max_er,
            min_score=min_score,
            max_score=max_score,
            stage=stage,
            email_status=email_status,
            niche=niche,
            brand_safety=brand_safety,
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
            limit=None if format == "csv" else limit,
            offset=0 if format == "csv" else offset,
        )

    if format == "csv":
        return _csv_response(
            items,
            [
                "id",
                "platform",
                "handle",
                "display_name",
                "niche",
                "country_guess",
                "followers",
                "avg_views",
                "engagement_rate",
                "view_follower_ratio",
                "score",
                "brand_safety_status",
                "email",
                "email_status",
                "stage",
                "discount_code",
                "attributed_views",
                "attributed_orders",
                "attributed_revenue",
                "seeding_cost",
                "profile_url",
            ],
            "creators_export.csv",
        )

    return {"creators": items, "total": total, "limit": limit, "offset": offset}


@app.post("/api/creators")
def create_creator(payload: CreatorCreate) -> dict[str, Any]:
    cfg = get_settings()
    with get_db() as conn:
        item = {
            "platform": payload.platform,
            "handle": payload.handle,
            "display_name": payload.display_name,
            "first_name": (payload.display_name.split() or [payload.handle])[0],
            "profile_url": f"https://{payload.platform}.com/@{payload.handle}",
            "niche": payload.niche,
            "country_guess": payload.country_guess,
            "followers": payload.followers,
            "avg_views": payload.avg_views,
            "engagement_rate": payload.engagement_rate,
            "bio": payload.bio,
            "links": payload.links,
            "email": payload.email,
            "email_source": "manual" if payload.email else None,
            "posts": [],
            "is_demo": cfg.is_demo,
        }
        cid, _ = _upsert_discovered_creator(conn, item, cfg)
        if payload.notes:
            conn.execute("UPDATE creators SET notes = ? WHERE id = ?", (payload.notes, cid))
        row = conn.execute("SELECT * FROM creators WHERE id = ?", (cid,)).fetchone()
    return {"creator": row_to_creator(row)}


@app.get("/api/creators/{creator_id}")
def get_creator_detail(creator_id: int) -> dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Creator not found")
        creator = row_to_creator(row)

        posts = [
            dict(p)
            for p in conn.execute(
                "SELECT * FROM creator_posts WHERE creator_id = ? ORDER BY published_at DESC LIMIT 10",
                (creator_id,),
            ).fetchall()
        ]
        timeline = []
        for ev in conn.execute(
            "SELECT * FROM timeline_events WHERE creator_id = ? ORDER BY created_at DESC LIMIT 50",
            (creator_id,),
        ).fetchall():
            d = dict(ev)
            d["metadata"] = json.loads(d.pop("metadata_json", "{}") or "{}")
            timeline.append(d)

        outbox = [
            dict(m)
            for m in conn.execute(
                "SELECT * FROM outbox_messages WHERE creator_id = ? ORDER BY created_at DESC LIMIT 20",
                (creator_id,),
            ).fetchall()
        ]
        seeding = [
            dict(s)
            for s in conn.execute(
                "SELECT * FROM seeding_requests WHERE creator_id = ? ORDER BY created_at DESC",
                (creator_id,),
            ).fetchall()
        ]

    return {
        "creator": creator,
        "posts": posts,
        "timeline": timeline,
        "outbox": outbox,
        "seeding_requests": seeding,
    }


@app.patch("/api/creators/{creator_id}")
def update_creator(creator_id: int, payload: CreatorUpdate) -> dict[str, Any]:
    now = utc_now_iso()
    cfg = get_settings()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Creator not found")
        existing = row_to_creator(row)

        updates: dict[str, Any] = {"updated_at": now}
        data = payload.model_dump(exclude_unset=True)
        non_nullable_fields = {
            "stage",
            "notes",
            "niche",
            "attributed_views",
            "attributed_orders",
            "attributed_revenue",
            "seeding_cost",
        }
        for field in (
            "stage",
            "email",
            "notes",
            "niche",
            "discount_code",
            "attributed_views",
            "attributed_orders",
            "attributed_revenue",
            "seeding_cost",
        ):
            if field in data:
                if field in non_nullable_fields and data[field] is None:
                    raise HTTPException(status_code=422, detail=f"Field '{field}' cannot be null.")
                updates[field] = data[field]

        if "email" in data and data["email"] != existing.get("email"):
            updates["email_status"] = "unknown"
            updates["email_verification_json"] = "{}"

        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        conn.execute(
            f"UPDATE creators SET {set_clause} WHERE id = ?",
            [*updates.values(), creator_id],
        )

        if "stage" in data and data["stage"] != existing["stage"]:
            log_timeline_event(
                conn,
                creator_id,
                "stage_change",
                f"Pipeline stage moved: {existing['stage']} -> {data['stage']}",
                {"from": existing["stage"], "to": data["stage"]},
            )
            # When moving to 'agreed', automatically create a manual-approval seeding draft request if none exists
            if data["stage"] == "agreed":
                has_req = conn.execute(
                    "SELECT id FROM seeding_requests WHERE creator_id = ? AND status != 'cancelled'",
                    (creator_id,),
                ).fetchone()
                if not has_req:
                    conn.execute(
                        """
                        INSERT INTO seeding_requests (
                            creator_id, product_name, sku, estimated_cogs,
                            shipping_address_status, status, notes, created_at, updated_at
                        ) VALUES (?, ?, 'SLM-ROPE-18K-SET', 28.5, 'pending_creator_confirmation', 'pending_approval',
                                  'Auto-created draft order request on stage=agreed (manual approval required; no Shopify API call).', ?, ?)
                        """,
                        (creator_id, cfg.default_brand_product, now, now),
                    )
                    log_timeline_event(
                        conn,
                        creator_id,
                        "seeding_draft",
                        "Created manual-approval seeding draft order request",
                    )

        updated_row = conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone()
    return {"creator": row_to_creator(updated_row)}


@app.delete("/api/creators/{creator_id}")
def delete_creator_gdpr(creator_id: int) -> dict[str, Any]:
    """GDPR / privacy delete-on-request: permanently purges a creator and all linked records."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, handle, platform FROM creators WHERE id = ?", (creator_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Creator not found")
        conn.execute("DELETE FROM creators WHERE id = ?", (creator_id,))
    return {
        "status": "purged",
        "creator_id": creator_id,
        "handle": row["handle"],
        "platform": row["platform"],
        "message": "Creator profile, contacts, posts, outbox history, and seeding requests permanently deleted.",
    }


@app.post("/api/creators/{creator_id}/extract-contacts")
def extract_creator_contacts_endpoint(creator_id: int) -> dict[str, Any]:
    cfg = get_settings()
    now = utc_now_iso()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Creator not found")
        creator = row_to_creator(row)
        extracted = extract_contacts(
            bio=creator["bio"],
            links=creator["links"],
            fetch_links=not cfg.is_demo and not creator["is_demo"],
        )
        new_email = extracted.get("primary_email") or creator.get("email")
        conn.execute(
            "UPDATE creators SET email = ?, email_source = ?, links_json = ?, updated_at = ? WHERE id = ?",
            (new_email, extracted.get("source") or creator.get("email_source"), json.dumps(extracted["links"]), now, creator_id),
        )
        log_timeline_event(
            conn,
            creator_id,
            "contact_extraction",
            f"Extracted {len(extracted['emails'])} candidate email(s) from bio/links",
            extracted,
        )
        updated = row_to_creator(conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone())
    return {"extracted": extracted, "creator": updated}


@app.post("/api/creators/{creator_id}/verify-email")
def verify_creator_email_endpoint(creator_id: int) -> dict[str, Any]:
    cfg = get_settings()
    now = utc_now_iso()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Creator not found")
        creator = row_to_creator(row)
        email = creator.get("email")
        if not email:
            # Try bio extraction first
            extracted = extract_contacts(bio=creator["bio"], links=creator["links"])
            email = extracted.get("primary_email")

        result = verify_email(email, settings=cfg)
        posts = [
            dict(p)
            for p in conn.execute(
                "SELECT * FROM creator_posts WHERE creator_id = ? ORDER BY published_at DESC LIMIT 10",
                (creator_id,),
            ).fetchall()
        ]
        scored = score_creator({**creator, "email": email, "email_status": result["status"]}, posts=posts, settings=cfg)

        conn.execute(
            """
            UPDATE creators
            SET email = ?, email_status = ?, email_verification_json = ?,
                score = ?, score_breakdown_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                email,
                result["status"],
                json.dumps(result),
                scored["score"],
                json.dumps(scored["breakdown"]),
                now,
                creator_id,
            ),
        )
        log_timeline_event(
            conn,
            creator_id,
            "email_verified",
            f"Email verification ({result['provider']}): {result['status']} — {result['details']}",
            result,
        )
        updated = row_to_creator(conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone())
    return {"verification": result, "creator": updated}


@app.post("/api/creators/{creator_id}/rescore")
def rescore_creator_endpoint(creator_id: int) -> dict[str, Any]:
    cfg = get_settings()
    now = utc_now_iso()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Creator not found")
        creator = row_to_creator(row)
        posts = [
            dict(p)
            for p in conn.execute(
                "SELECT * FROM creator_posts WHERE creator_id = ? ORDER BY published_at DESC LIMIT 10",
                (creator_id,),
            ).fetchall()
        ]
        scored = score_creator(creator, posts=posts, settings=cfg)
        conn.execute(
            """
            UPDATE creators
            SET score = ?, view_follower_ratio = ?, score_breakdown_json = ?,
                brand_safety_status = ?, brand_safety_flags_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                scored["score"],
                scored["view_follower_ratio"],
                json.dumps(scored["breakdown"]),
                scored["brand_safety_status"],
                json.dumps(scored["brand_safety_flags"]),
                now,
                creator_id,
            ),
        )
        log_timeline_event(
            conn,
            creator_id,
            "rescored",
            f"Re-scored creator: {scored['score']}/100 ({scored['tier']}, safety: {scored['brand_safety_status']})",
            scored,
        )
        updated = row_to_creator(conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone())
    return {"scoring": scored, "creator": updated}


@app.post("/api/creators/{creator_id}/sync-crm")
def sync_creator_to_crm_endpoint(creator_id: int) -> dict[str, Any]:
    cfg = get_settings()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Creator not found")
        creator = row_to_creator(row)
        try:
            res = sync_to_crm(creator, settings=cfg)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Krayin CRM sync failed: {exc}") from exc
        conn.execute(
            "UPDATE creators SET krayin_lead_id = ?, krayin_synced_at = ?, updated_at = ? WHERE id = ?",
            (res["lead_id"], res["synced_at"], utc_now_iso(), creator_id),
        )
        log_timeline_event(conn, creator_id, "crm_sync", res["message"], res)
        updated = row_to_creator(conn.execute("SELECT * FROM creators WHERE id = ?", (creator_id,)).fetchone())
    return {"sync": res, "creator": updated}


# ── Krayin CRM Webhook ──────────────────────────────────────────────────


@app.post("/api/webhooks/krayin")
def krayin_webhook(
    payload: KrayinWebhookPayload,
    x_krayin_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    cfg = get_settings()
    if cfg.krayin_webhook_secret and x_krayin_signature != cfg.krayin_webhook_secret:
        raise HTTPException(status_code=401, detail="Invalid X-Krayin-Signature header")

    if payload.creator_id is None and payload.lead_id is None and not payload.email:
        raise HTTPException(status_code=400, detail="Provide creator_id, lead_id, or email to match a creator.")

    mapped_stage = map_krayin_stage(payload.stage)
    now = utc_now_iso()
    with get_db() as conn:
        row = None
        if payload.creator_id is not None:
            row = conn.execute("SELECT * FROM creators WHERE id = ?", (payload.creator_id,)).fetchone()
        if row is None and payload.lead_id is not None:
            row = conn.execute(
                "SELECT * FROM creators WHERE krayin_lead_id = ?", (str(payload.lead_id),)
            ).fetchone()
        if row is None and payload.email:
            row = conn.execute(
                "SELECT * FROM creators WHERE LOWER(email) = ?", (payload.email.lower(),)
            ).fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Matching creator not found for Krayin webhook")

        cid = int(row["id"])
        old_stage = row["stage"]
        conn.execute(
            "UPDATE creators SET stage = ?, krayin_synced_at = ?, updated_at = ? WHERE id = ?",
            (mapped_stage, now, now, cid),
        )
        log_timeline_event(
            conn,
            cid,
            "krayin_webhook",
            f"Krayin CRM webhook updated stage: {old_stage} -> {mapped_stage}",
            {"event": payload.event, "raw_stage": payload.stage},
        )
        updated = row_to_creator(conn.execute("SELECT * FROM creators WHERE id = ?", (cid,)).fetchone())

    return {"status": "ok", "creator_id": cid, "stage": mapped_stage, "creator": updated}


# ── Pipeline & Seeding Draft Order Requests ─────────────────────────────


@app.get("/api/pipeline")
def get_pipeline(
    platform: str | None = None,
    niche: str | None = None,
    format: Literal["json", "csv"] = Query(default="json"),
):
    with get_db() as conn:
        creators, _ = _query_creators(
            conn,
            platform=platform,
            niche=niche,
            sort_by="score",
            sort_dir="desc",
            limit=500,
        )

    if format == "csv":
        return _csv_response(
            creators,
            [
                "id",
                "stage",
                "platform",
                "handle",
                "display_name",
                "followers",
                "engagement_rate",
                "score",
                "email",
                "email_status",
                "discount_code",
                "attributed_revenue",
            ],
            "pipeline_export.csv",
        )

    columns: dict[str, list[dict[str, Any]]] = {s: [] for s in PIPELINE_STAGES}
    for c in creators:
        st = c["stage"] if c["stage"] in columns else "found"
        columns[st].append(c)

    summary = [
        {
            "stage": s,
            "count": len(columns[s]),
            "total_followers": sum(int(c["followers"]) for c in columns[s]),
            "attributed_revenue": round(sum(float(c["attributed_revenue"]) for c in columns[s]), 2),
        }
        for s in PIPELINE_STAGES
    ]
    return {"stages": PIPELINE_STAGES, "summary": summary, "columns": columns}


@app.get("/api/seeding")
def list_seeding_requests(
    status: str | None = None,
    format: Literal["json", "csv"] = Query(default="json"),
):
    with get_db() as conn:
        sql = """
            SELECT sr.*, c.handle, c.display_name, c.platform, c.email, c.stage AS creator_stage
            FROM seeding_requests sr
            JOIN creators c ON c.id = sr.creator_id
        """
        params: list[Any] = []
        if status and status != "all":
            sql += " WHERE sr.status = ?"
            params.append(status)
        sql += " ORDER BY sr.created_at DESC"
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]

    if format == "csv":
        return _csv_response(
            rows,
            [
                "id",
                "creator_id",
                "handle",
                "display_name",
                "platform",
                "email",
                "product_name",
                "sku",
                "estimated_cogs",
                "shipping_address_status",
                "status",
                "created_at",
            ],
            "seeding_requests.csv",
        )

    return {"seeding_requests": rows}


@app.post("/api/creators/{creator_id}/seeding")
def create_seeding_request(creator_id: int, payload: SeedingCreateRequest) -> dict[str, Any]:
    """Create a manual-approval draft order request record ONLY (no Shopify API call)."""
    now = utc_now_iso()
    with get_db() as conn:
        row = conn.execute("SELECT id, handle FROM creators WHERE id = ?", (creator_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Creator not found")
        cur = conn.execute(
            """
            INSERT INTO seeding_requests (
                creator_id, product_name, sku, estimated_cogs,
                shipping_address_status, status, notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'pending_creator_confirmation', 'pending_approval', ?, ?, ?)
            """,
            (
                creator_id,
                payload.product_name,
                payload.sku,
                payload.estimated_cogs,
                payload.notes or "Manual fulfillment approval required — no automated Shopify call.",
                now,
                now,
            ),
        )
        req_id = int(cur.lastrowid)
        log_timeline_event(
            conn,
            creator_id,
            "seeding_draft",
            f"Created draft seeding request for {payload.product_name} (SKU: {payload.sku})",
            {"seeding_request_id": req_id},
        )
        req_row = dict(conn.execute("SELECT * FROM seeding_requests WHERE id = ?", (req_id,)).fetchone())
    return {"seeding_request": req_row}


@app.patch("/api/seeding/{request_id}")
def update_seeding_request(request_id: int, payload: SeedingUpdateRequest) -> dict[str, Any]:
    now = utc_now_iso()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM seeding_requests WHERE id = ?", (request_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Seeding request not found")

        updates: dict[str, Any] = {"updated_at": now}
        data = payload.model_dump(exclude_unset=True)
        for field in ("status", "shipping_address_status", "notes"):
            if field in data:
                if data[field] is None:
                    raise HTTPException(status_code=422, detail=f"Field '{field}' cannot be null.")
                updates[field] = data[field]

        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        conn.execute(f"UPDATE seeding_requests SET {set_clause} WHERE id = ?", [*updates.values(), request_id])

        if data.get("status") == "shipped":
            conn.execute(
                "UPDATE creators SET stage = CASE WHEN stage IN ('found','contacted','replied','agreed') THEN 'seeded' ELSE stage END, seeding_cost = CASE WHEN seeding_cost = 0 THEN ? ELSE seeding_cost END, updated_at = ? WHERE id = ?",
                (float(row["estimated_cogs"]) + 8.5, now, int(row["creator_id"])),
            )
            log_timeline_event(
                conn,
                int(row["creator_id"]),
                "seeding_shipped",
                f"Seeding order marked shipped ({row['product_name']})",
            )

        updated = dict(conn.execute("SELECT * FROM seeding_requests WHERE id = ?", (request_id,)).fetchone())
    return {"seeding_request": updated}


# ── Sequences CRUD, Live Preview, Enrollment & Outbox ───────────────────


@app.get("/api/sequences")
def list_sequences() -> dict[str, Any]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM sequences ORDER BY id ASC").fetchall()
        sequences = []
        for r in rows:
            s = row_to_sequence(r)
            stats = conn.execute(
                """
                SELECT
                    COUNT(*) AS enrolled,
                    SUM(CASE WHEN status = 'replied' THEN 1 ELSE 0 END) AS replied,
                    SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) AS active
                FROM sequence_enrollments WHERE sequence_id = ?
                """,
                (s["id"],),
            ).fetchone()
            s["enrolled_count"] = int(stats["enrolled"] or 0)
            s["replied_count"] = int(stats["replied"] or 0)
            s["active_count"] = int(stats["active"] or 0)
            sequences.append(s)
    return {"sequences": sequences}


@app.post("/api/sequences")
def create_sequence(payload: SequenceCreate) -> dict[str, Any]:
    now = utc_now_iso()
    steps_data = [st.model_dump() for st in payload.steps]
    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO sequences (
                name, description, product_name, steps_json,
                send_window_start, send_window_end, daily_cap,
                auto_stop_on_reply, active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name,
                payload.description,
                payload.product_name,
                json.dumps(steps_data),
                payload.send_window_start,
                payload.send_window_end,
                payload.daily_cap,
                1 if payload.auto_stop_on_reply else 0,
                1 if payload.active else 0,
                now,
                now,
            ),
        )
        seq_id = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM sequences WHERE id = ?", (seq_id,)).fetchone()
    return {"sequence": row_to_sequence(row)}


@app.get("/api/sequences/{sequence_id}")
def get_sequence(sequence_id: int) -> dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM sequences WHERE id = ?", (sequence_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Sequence not found")
    return {"sequence": row_to_sequence(row)}


@app.patch("/api/sequences/{sequence_id}")
def update_sequence(sequence_id: int, payload: SequenceUpdate) -> dict[str, Any]:
    now = utc_now_iso()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM sequences WHERE id = ?", (sequence_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Sequence not found")

        data = payload.model_dump(exclude_unset=True)
        updates: dict[str, Any] = {"updated_at": now}
        for field in ("name", "description", "product_name", "send_window_start", "send_window_end", "daily_cap"):
            if field in data:
                if data[field] is None:
                    raise HTTPException(status_code=422, detail=f"Field '{field}' cannot be null.")
                updates[field] = data[field]
        if "steps" in data:
            if data["steps"] is None or len(data["steps"]) == 0:
                raise HTTPException(status_code=422, detail="Field 'steps' must contain at least one step.")
            updates["steps_json"] = json.dumps(data["steps"])
        if "auto_stop_on_reply" in data:
            if data["auto_stop_on_reply"] is None:
                raise HTTPException(status_code=422, detail="Field 'auto_stop_on_reply' cannot be null.")
            updates["auto_stop_on_reply"] = 1 if data["auto_stop_on_reply"] else 0
        if "active" in data:
            if data["active"] is None:
                raise HTTPException(status_code=422, detail="Field 'active' cannot be null.")
            updates["active"] = 1 if data["active"] else 0

        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        conn.execute(f"UPDATE sequences SET {set_clause} WHERE id = ?", [*updates.values(), sequence_id])
        updated = row_to_sequence(conn.execute("SELECT * FROM sequences WHERE id = ?", (sequence_id,)).fetchone())
    return {"sequence": updated}


@app.delete("/api/sequences/{sequence_id}")
def delete_sequence(sequence_id: int) -> dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT id FROM sequences WHERE id = ?", (sequence_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Sequence not found")
        conn.execute("DELETE FROM sequences WHERE id = ?", (sequence_id,))
    return {"status": "deleted", "sequence_id": sequence_id}


@app.post("/api/sequences/{sequence_id}/preview")
def preview_sequence_step(
    sequence_id: int,
    payload: SequencePreviewRequest = Body(default_factory=SequencePreviewRequest),
) -> dict[str, Any]:
    cfg = get_settings()
    with get_db() as conn:
        seq_row = conn.execute("SELECT * FROM sequences WHERE id = ?", (sequence_id,)).fetchone()
        if not seq_row:
            raise HTTPException(status_code=404, detail="Sequence not found")
        seq = row_to_sequence(seq_row)

        if payload.creator_id is not None:
            c_row = conn.execute("SELECT * FROM creators WHERE id = ?", (payload.creator_id,)).fetchone()
            if not c_row:
                raise HTTPException(status_code=404, detail="Creator not found")
        else:
            c_row = conn.execute(
                "SELECT * FROM creators WHERE email IS NOT NULL ORDER BY score DESC LIMIT 1"
            ).fetchone()

        if c_row:
            creator = row_to_creator(c_row)
            post_row = conn.execute(
                "SELECT title FROM creator_posts WHERE creator_id = ? ORDER BY published_at DESC LIMIT 1",
                (creator["id"],),
            ).fetchone()
            recent_video = post_row["title"] if post_row else "your recent waterproof jewelry video"
        else:
            creator = {
                "first_name": "Maya",
                "display_name": "Maya Mercer",
                "handle": "mayamercer",
                "email": "maya.mercer@creator-demo.example.com",
                "unsubscribe_token": "preview-token-demo",
            }
            recent_video = "30-day shower & ocean test: waterproof gold jewelry"

    steps = seq["steps"]
    if not steps:
        raise HTTPException(status_code=400, detail="Sequence has no steps configured")
    step_obj = next((s for s in steps if s["step"] == payload.step_number), steps[0])
    subject, body = render_template_step(
        step_obj["subject"],
        step_obj["body"],
        creator,
        recent_video,
        seq["product_name"] or cfg.default_brand_product,
        cfg,
    )
    return {
        "from_email": f"{cfg.sender_name} <{cfg.sender_email}>",
        "to_email": creator.get("email") or "no-email@creator-demo.example.com",
        "step_number": step_obj["step"],
        "delay_days": step_obj.get("delay_days", 0),
        "subject": subject,
        "body_text": body,
        "creator_handle": creator.get("handle"),
        "recent_video": recent_video,
    }


@app.post("/api/sequences/{sequence_id}/enroll")
def enroll_creators_in_sequence(sequence_id: int, payload: SequenceEnrollRequest) -> dict[str, Any]:
    cfg = get_settings()
    now = utc_now_iso()

    with get_db() as conn:
        seq_row = conn.execute("SELECT * FROM sequences WHERE id = ?", (sequence_id,)).fetchone()
        if not seq_row:
            raise HTTPException(status_code=404, detail="Sequence not found")
        seq = row_to_sequence(seq_row)
        steps = sorted(seq["steps"], key=lambda x: x["step"])
        if not steps:
            raise HTTPException(status_code=400, detail="Sequence has no steps configured")

        sent_today = count_sent_today(conn, cfg.sender_email)
        daily_cap = int(seq.get("daily_cap") or cfg.default_daily_mailbox_cap)

        enrolled: list[int] = []
        skipped: list[dict[str, Any]] = []
        created_messages: list[dict[str, Any]] = []

        for cid in payload.creator_ids:
            c_row = conn.execute("SELECT * FROM creators WHERE id = ?", (cid,)).fetchone()
            if not c_row:
                skipped.append({"creator_id": cid, "reason": "not_found"})
                continue
            creator = row_to_creator(c_row)

            if creator["unsubscribed"]:
                skipped.append({"creator_id": cid, "handle": creator["handle"], "reason": "unsubscribed"})
                continue
            if not creator.get("email"):
                skipped.append({"creator_id": cid, "handle": creator["handle"], "reason": "missing_email"})
                continue
            if creator["email_status"] == "invalid":
                skipped.append({"creator_id": cid, "handle": creator["handle"], "reason": "invalid_email"})
                continue

            existing_enr = conn.execute(
                "SELECT id FROM sequence_enrollments WHERE sequence_id = ? AND creator_id = ?",
                (sequence_id, cid),
            ).fetchone()
            if existing_enr:
                skipped.append({"creator_id": cid, "handle": creator["handle"], "reason": "already_enrolled"})
                continue

            post_row = conn.execute(
                "SELECT title FROM creator_posts WHERE creator_id = ? ORDER BY published_at DESC LIMIT 1",
                (cid,),
            ).fetchone()
            recent_video = post_row["title"] if post_row else "your recent video"

            ecur = conn.execute(
                """
                INSERT INTO sequence_enrollments (
                    sequence_id, creator_id, current_step, status, enrolled_at, updated_at
                ) VALUES (?, ?, 1, 'active', ?, ?)
                """,
                (sequence_id, cid, now, now),
            )
            enrollment_id = int(ecur.lastrowid)

            for st in steps:
                subj, body = render_template_step(
                    st["subject"],
                    st["body"],
                    creator,
                    recent_video,
                    seq["product_name"] or cfg.default_brand_product,
                    cfg,
                )
                scheduled_for = compute_scheduled_timestamp(
                    delay_days=int(st.get("delay_days", 0)),
                    send_window_start=seq["send_window_start"],
                    send_window_end=seq["send_window_end"],
                )

                if st["step"] == 1:
                    if sent_today >= daily_cap:
                        status = "queued_cap_reached"
                        provider = "dry_run_outbox"
                        provider_msg_id = None
                        sent_at = None
                    else:
                        try:
                            delivery = send_via_postal(
                                to_email=creator["email"],
                                subject=subj,
                                body_text=body,
                                unsubscribe_token=creator["unsubscribe_token"],
                                settings=cfg,
                            )
                        except httpx.HTTPError as exc:
                            raise HTTPException(
                                status_code=502,
                                detail=f"Postal delivery failed: {exc}",
                            ) from exc
                        status = delivery["status"]
                        provider = delivery["provider"]
                        provider_msg_id = delivery["provider_message_id"]
                        sent_at = delivery["sent_at"]
                        sent_today += 1
                else:
                    status = "queued"
                    provider = "postal" if (cfg.postal_url and cfg.postal_api_key and not cfg.is_demo) else "dry_run_outbox"
                    provider_msg_id = None
                    sent_at = None

                mcur = conn.execute(
                    """
                    INSERT INTO outbox_messages (
                        creator_id, sequence_id, enrollment_id, step_number,
                        to_email, from_email, subject, body_text,
                        status, provider, provider_message_id, scheduled_for, sent_at, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cid,
                        sequence_id,
                        enrollment_id,
                        st["step"],
                        creator["email"],
                        cfg.sender_email,
                        subj,
                        body,
                        status,
                        provider,
                        provider_msg_id,
                        scheduled_for,
                        sent_at,
                        now,
                    ),
                )
                if st["step"] == 1:
                    created_messages.append({"id": int(mcur.lastrowid), "creator_id": cid, "status": status})

            if creator["stage"] == "found":
                conn.execute("UPDATE creators SET stage = 'contacted', updated_at = ? WHERE id = ?", (now, cid))

            log_timeline_event(
                conn,
                cid,
                "outreach",
                f"Enrolled in sequence '{seq['name']}' ({len(steps)} steps scheduled)",
                {"sequence_id": sequence_id},
            )
            enrolled.append(cid)

    return {
        "sequence_id": sequence_id,
        "enrolled_count": len(enrolled),
        "enrolled_ids": enrolled,
        "skipped": skipped,
        "messages": created_messages,
        "daily_cap": daily_cap,
        "sent_today": sent_today,
    }


@app.get("/api/outbox")
def list_outbox(
    status: str | None = None,
    sequence_id: int | None = None,
    search: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    format: Literal["json", "csv"] = Query(default="json"),
):
    where: list[str] = []
    params: list[Any] = []
    if status and status != "all":
        where.append("m.status = ?")
        params.append(status)
    if sequence_id is not None:
        where.append("m.sequence_id = ?")
        params.append(sequence_id)
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        where.append(
            "(LOWER(m.to_email) LIKE ? OR LOWER(m.subject) LIKE ? OR LOWER(c.handle) LIKE ? OR LOWER(c.display_name) LIKE ?)"
        )
        params.extend([q, q, q, q])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    sql = f"""
        SELECT m.*, c.handle, c.display_name, c.platform, c.stage AS creator_stage,
               COALESCE(s.name, 'Direct') AS sequence_name
        FROM outbox_messages m
        JOIN creators c ON c.id = m.creator_id
        LEFT JOIN sequences s ON s.id = m.sequence_id
        {where_sql}
        ORDER BY m.created_at DESC, m.step_number ASC
    """
    exec_params = list(params)
    if format != "csv":
        sql += " LIMIT ?"
        exec_params.append(limit)

    with get_db() as conn:
        rows = [dict(r) for r in conn.execute(sql, exec_params).fetchall()]
        counts_rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM outbox_messages GROUP BY status"
        ).fetchall()
        status_counts = {r["status"]: int(r["cnt"]) for r in counts_rows}

    if format == "csv":
        return _csv_response(
            rows,
            [
                "id",
                "creator_id",
                "handle",
                "display_name",
                "platform",
                "sequence_name",
                "step_number",
                "to_email",
                "from_email",
                "subject",
                "status",
                "provider",
                "scheduled_for",
                "sent_at",
                "replied_at",
            ],
            "outbox_export.csv",
        )

    return {"messages": rows, "status_counts": status_counts}


@app.post("/api/outbox/{message_id}/simulate-reply")
def simulate_outbox_reply(
    message_id: int,
    payload: OutboxReplyRequest = Body(default_factory=OutboxReplyRequest),
) -> dict[str, Any]:
    """Record a creator reply: auto-stops pending follow-ups and advances pipeline stage to replied."""
    now = utc_now_iso()
    with get_db() as conn:
        msg = conn.execute("SELECT * FROM outbox_messages WHERE id = ?", (message_id,)).fetchone()
        if not msg:
            raise HTTPException(status_code=404, detail="Outbox message not found")

        cid = int(msg["creator_id"])
        enr_id = msg["enrollment_id"]

        conn.execute(
            "UPDATE outbox_messages SET status = 'replied', replied_at = ?, reply_snippet = ? WHERE id = ?",
            (now, payload.reply_snippet, message_id),
        )

        stopped_count = 0
        if enr_id is not None:
            conn.execute(
                "UPDATE sequence_enrollments SET status = 'replied', stop_reason = 'auto_stopped_on_reply', updated_at = ? WHERE id = ?",
                (now, enr_id),
            )
            cur = conn.execute(
                "UPDATE outbox_messages SET status = 'stopped_on_reply' WHERE enrollment_id = ? AND id != ? AND status IN ('queued', 'queued_cap_reached')",
                (enr_id, message_id),
            )
            stopped_count = cur.rowcount

        conn.execute(
            "UPDATE creators SET stage = CASE WHEN stage IN ('found', 'contacted') THEN 'replied' ELSE stage END, updated_at = ? WHERE id = ?",
            (now, cid),
        )
        log_timeline_event(
            conn,
            cid,
            "reply",
            f"Creator replied — auto-stopped {stopped_count} remaining follow-up step(s)",
            {"message_id": message_id, "snippet": payload.reply_snippet},
        )
    return {
        "status": "replied",
        "message_id": message_id,
        "creator_id": cid,
        "stopped_followups": stopped_count,
    }


# ── CAN-SPAM One-Click Unsubscribe ──────────────────────────────────────


@app.api_route("/api/unsubscribe/{token}", methods=["GET", "POST"])
def unsubscribe_creator(token: str):
    now = utc_now_iso()
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, handle, email FROM creators WHERE unsubscribe_token = ?", (token,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Invalid or already-purged unsubscribe token.")

        cid = int(row["id"])
        conn.execute("UPDATE creators SET unsubscribed = 1, updated_at = ? WHERE id = ?", (now, cid))
        conn.execute(
            "UPDATE sequence_enrollments SET status = 'unsubscribed', stop_reason = 'creator_unsubscribed', updated_at = ? WHERE creator_id = ? AND status = 'active'",
            (now, cid),
        )
        conn.execute(
            "UPDATE outbox_messages SET status = 'stopped_unsubscribed' WHERE creator_id = ? AND status IN ('queued', 'queued_cap_reached')",
            (cid,),
        )
        log_timeline_event(
            conn,
            cid,
            "unsubscribed",
            "Creator clicked one-click CAN-SPAM unsubscribe link — all pending outreach halted",
        )

    safe_identity = html.escape(str(row["email"] or row["handle"]))
    html_page = f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Unsubscribed — Open Creator CRM</title>
<style>body{{background:#09090b;color:#f4f4f5;font-family:system-ui,-apple-system,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0}}.card{{background:#111113;border:1px solid #27272a;border-radius:12px;padding:32px;max-width:460px;text-align:center}}h1{{margin:0 0 12px;font-size:20px}}p{{color:#a1a1aa;font-size:14px;line-height:1.5}}</style>
</head>
<body><div class="card">
<h1>You're unsubscribed</h1>
<p><strong>{safe_identity}</strong> has been removed from all future creator seeding outreach sequences immediately.</p>
<p>To request full deletion of your stored contact record (GDPR/CCPA), reply to our outreach email or contact our partnerships team.</p>
</div></body></html>"""
    return HTMLResponse(content=html_page, status_code=200)


# ── Overview Stats & Analytics ──────────────────────────────────────────


@app.get("/api/stats")
def get_overview_stats() -> dict[str, Any]:
    with get_db() as conn:
        totals = conn.execute(
            """
            SELECT
                COUNT(*) AS creators_found,
                SUM(CASE WHEN email_status = 'safe' THEN 1 ELSE 0 END) AS verified_emails,
                SUM(CASE WHEN email IS NOT NULL AND email != '' THEN 1 ELSE 0 END) AS total_with_email,
                SUM(CASE WHEN stage IN ('contacted','replied','agreed','seeded','posted') THEN 1 ELSE 0 END) AS contacted_total,
                SUM(CASE WHEN stage IN ('replied','agreed','seeded','posted') THEN 1 ELSE 0 END) AS replied_total,
                SUM(CASE WHEN stage = 'agreed' THEN 1 ELSE 0 END) AS agreed_count,
                SUM(CASE WHEN stage IN ('seeded','posted') THEN 1 ELSE 0 END) AS seeded_total,
                SUM(CASE WHEN stage = 'posted' THEN 1 ELSE 0 END) AS posted_total,
                COALESCE(SUM(attributed_views), 0) AS attributed_views,
                COALESCE(SUM(attributed_orders), 0) AS attributed_orders,
                COALESCE(SUM(attributed_revenue), 0.0) AS attributed_revenue,
                COALESCE(SUM(seeding_cost), 0.0) AS total_seeding_cost,
                COALESCE(AVG(score), 0.0) AS avg_score
            FROM creators
            """
        ).fetchone()

        contacted_total = int(totals["contacted_total"] or 0)
        replied_total = int(totals["replied_total"] or 0)
        reply_rate = round((replied_total / contacted_total) * 100.0, 1) if contacted_total > 0 else 0.0
        attr_rev = round(float(totals["attributed_revenue"] or 0.0), 2)
        seed_cost = round(float(totals["total_seeding_cost"] or 0.0), 2)
        roi_multiple = round(attr_rev / seed_cost, 2) if seed_cost > 0 else 0.0

        # Pipeline funnel counts
        stage_rows = conn.execute(
            "SELECT stage, COUNT(*) AS cnt, COALESCE(SUM(attributed_revenue), 0) AS rev FROM creators GROUP BY stage"
        ).fetchall()
        stage_map = {r["stage"]: {"count": int(r["cnt"]), "revenue": round(float(r["rev"]), 2)} for r in stage_rows}
        pipeline_funnel = [
            {
                "stage": st,
                "label": st.title(),
                "count": stage_map.get(st, {}).get("count", 0),
                "revenue": stage_map.get(st, {}).get("revenue", 0.0),
            }
            for st in PIPELINE_STAGES
        ]

        # Platform breakdown
        platform_rows = conn.execute(
            """
            SELECT platform, COUNT(*) AS creators,
                   SUM(CASE WHEN email_status = 'safe' THEN 1 ELSE 0 END) AS verified,
                   SUM(CASE WHEN stage = 'posted' THEN 1 ELSE 0 END) AS posted,
                   ROUND(AVG(score), 1) AS avg_score,
                   ROUND(COALESCE(SUM(attributed_revenue), 0), 2) AS revenue
            FROM creators GROUP BY platform ORDER BY creators DESC
            """
        ).fetchall()
        by_platform = [dict(r) for r in platform_rows]

        # Niche breakdown
        niche_rows = conn.execute(
            """
            SELECT niche, COUNT(*) AS creators,
                   ROUND(AVG(engagement_rate), 2) AS avg_er,
                   ROUND(AVG(score), 1) AS avg_score,
                   ROUND(COALESCE(SUM(attributed_revenue), 0), 2) AS revenue
            FROM creators GROUP BY niche ORDER BY revenue DESC, creators DESC
            """
        ).fetchall()
        by_niche = [dict(r) for r in niche_rows]

        # Email status breakdown
        email_rows = conn.execute(
            "SELECT email_status AS status, COUNT(*) AS count FROM creators GROUP BY email_status"
        ).fetchall()
        by_email_status = [dict(r) for r in email_rows]

        # Weekly velocity chart (derived from creator & outbox timestamps)
        weekly_rows = conn.execute(
            """
            SELECT substr(created_at, 1, 10) AS day,
                   COUNT(*) AS discovered,
                   SUM(CASE WHEN stage IN ('contacted','replied','agreed','seeded','posted') THEN 1 ELSE 0 END) AS contacted,
                   SUM(CASE WHEN stage = 'posted' THEN 1 ELSE 0 END) AS posted,
                   ROUND(COALESCE(SUM(attributed_revenue), 0), 2) AS revenue
            FROM creators
            GROUP BY substr(created_at, 1, 10)
            ORDER BY day ASC
            """
        ).fetchall()
        # Bucket into 8 crisp cohorts for clean chart display
        raw_days = [dict(r) for r in weekly_rows]
        velocity: list[dict[str, Any]] = []
        if raw_days:
            chunk_size = max(1, (len(raw_days) + 7) // 8)
            for i in range(0, len(raw_days), chunk_size):
                chunk = raw_days[i : i + chunk_size]
                label = chunk[0]["day"][5:]  # MM-DD
                velocity.append(
                    {
                        "period": label,
                        "discovered": sum(x["discovered"] for x in chunk),
                        "contacted": sum(x["contacted"] for x in chunk),
                        "posted": sum(x["posted"] for x in chunk),
                        "revenue": round(sum(float(x["revenue"]) for x in chunk), 2),
                    }
                )

        # Top performing posted creators
        top_posted = [
            row_to_creator(r)
            for r in conn.execute(
                "SELECT * FROM creators WHERE stage = 'posted' ORDER BY attributed_revenue DESC LIMIT 12"
            ).fetchall()
        ]

        pending_seeding = int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM seeding_requests WHERE status = 'pending_approval'"
            ).fetchone()["c"]
        )

    return {
        "kpis": {
            "creators_found": int(totals["creators_found"] or 0),
            "verified_emails": int(totals["verified_emails"] or 0),
            "total_with_email": int(totals["total_with_email"] or 0),
            "contacted": contacted_total,
            "replied": replied_total,
            "reply_rate": reply_rate,
            "agreed": int(totals["agreed_count"] or 0),
            "seeded": int(totals["seeded_total"] or 0),
            "posted": int(totals["posted_total"] or 0),
            "attributed_views": int(totals["attributed_views"] or 0),
            "attributed_orders": int(totals["attributed_orders"] or 0),
            "attributed_revenue": attr_rev,
            "total_seeding_cost": seed_cost,
            "roi_multiple": roi_multiple,
            "avg_score": round(float(totals["avg_score"] or 0.0), 1),
            "pending_seeding_approvals": pending_seeding,
        },
        "pipeline_funnel": pipeline_funnel,
        "by_platform": by_platform,
        "by_niche": by_niche,
        "by_email_status": by_email_status,
        "velocity": velocity,
        "top_posted": top_posted,
    }


# ── Static Frontend Serving & SPA Fallback ──────────────────────────────


if (WEB_DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIST_DIR / "assets")), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")

    if WEB_DIST_DIR.exists():
        web_dist_resolved = WEB_DIST_DIR.resolve()
        candidate = (WEB_DIST_DIR / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(web_dist_resolved):
            return FileResponse(candidate)
        index_file = WEB_DIST_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)

    return Response(
        content="Open Creator CRM API is running. Build the frontend with `cd web && npm install && npm run build`.",
        media_type="text/plain",
        status_code=200,
    )
