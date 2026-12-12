"""TikTok creator discovery via davidteather/TikTok-Api (optional 'full' extra).

Upstream repo: https://github.com/davidteather/TikTok-Api (MIT)
TikTokApi is imported lazily so default installations stay fast without Playwright/Chromium.
Install optional extra: `uv pip install -e ".[full]" && playwright install chromium`.
Requires `TIKTOK_MS_TOKEN` in .env; never hits live TikTok endpoints when unset.
"""

from __future__ import annotations

import asyncio
import hashlib
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from app.adapters.rate_limit import PLATFORM_LIMITERS, cache_get, cache_set, make_cache_key
from app.config import Settings, get_settings


def _build_demo_tiktok_creators(
    keywords: list[str],
    min_followers: int,
    max_followers: int,
    limit: int,
) -> list[dict[str, Any]]:
    seed_int = int(
        hashlib.sha256(f"tt:{','.join(sorted(keywords))}:{min_followers}:{max_followers}".encode()).hexdigest()[:8],
        16,
    )
    rng = random.Random(seed_int)
    first_names = [
        "Zoe", "Bryn", "Lola", "Sasha", "Mila", "Talia", "Avery", "Reese", "Kylie", "Nora",
        "Skylar", "Cleo", "Rory", "Jules",
    ]
    last_names = [
        "Hart", "Brooks", "Solis", "Park", "Bennett", "Hayes", "Vega", "Quinn", "Reed", "Cruz",
    ]
    kw_primary = (keywords[0] if keywords else "waterproof jewelry").strip().lstrip("#@")
    slug_kw = "".join(c for c in kw_primary.lower() if c.isalnum())[:12] or "grwm"

    low = max(1000, min_followers)
    high = max(low + 5000, min(max_followers, 900000))
    now = datetime.now(timezone.utc)
    results: list[dict[str, Any]] = []

    for i in range(min(limit, 12)):
        fn = first_names[(seed_int + i) % len(first_names)]
        ln = last_names[(seed_int + i * 2) % len(last_names)]
        handle = f"{fn.lower()}.{slug_kw[:6]}{rng.randint(10, 99)}"
        followers = rng.randint(low, high)
        vf_ratio = round(rng.uniform(0.35, 1.45), 3)
        avg_views = max(1200, int(followers * vf_ratio))
        er = round(rng.uniform(4.1, 11.4), 2)
        email = f"collab.{fn.lower()}{ln.lower()[:3]}@creator-demo.example.com" if rng.random() < 0.78 else None

        posts = []
        for p in range(6):
            p_views = max(900, int(avg_views * rng.uniform(0.55, 1.85)))
            p_likes = int(p_views * (er / 100.0) * rng.uniform(0.8, 1.1))
            p_comments = max(6, int(p_likes * rng.uniform(0.02, 0.06)))
            title = rng.choice([
                f"GRWM featuring my favorite {kw_primary} pieces ✨",
                f"Ocean & sweat test: does this {kw_primary} actually tarnish?",
                f"3 dainty gold stacks for summer #{slug_kw}",
                f"POV: you never take off your {kw_primary}",
                f"Clean girl beauty + {kw_primary} essentials under $60",
            ])
            posts.append(
                {
                    "external_id": f"tt_{handle}_{p}",
                    "title": title,
                    "caption": f"{title} #fyp #grwm #{slug_kw}",
                    "url": f"https://www.tiktok.com/@{handle}/video/{10000000 + seed_int % 999999 + p}",
                    "views": p_views,
                    "likes": p_likes,
                    "comments": p_comments,
                    "published_at": (now - timedelta(days=(p + 1) * 3)).replace(microsecond=0).isoformat(),
                }
            )

        results.append(
            {
                "platform": "tiktok",
                "handle": handle,
                "display_name": f"{fn} {ln}",
                "first_name": fn,
                "profile_url": f"https://www.tiktok.com/@{handle}",
                "niche": "grwm-lifestyle" if "grwm" in kw_primary.lower() else "waterproof-jewelry",
                "country_guess": rng.choice(["US", "US", "US", "CA", "UK"]),
                "followers": followers,
                "avg_views": avg_views,
                "engagement_rate": er,
                "bio": f"GRWM, {kw_primary} & coastal clean beauty. PR / gifting: {email or 'link below'}",
                "links": [f"https://beacons.example.com/{handle}"],
                "email": email,
                "email_source": "tiktok_bio" if email else None,
                "posts": posts,
                "is_demo": True,
            }
        )
    return results


async def _fetch_live_tiktok(
    keywords: list[str],
    min_followers: int,
    max_followers: int,
    limit: int,
    ms_token: str,
    proxy_url: str,
) -> list[dict[str, Any]]:
    from TikTokApi import TikTokApi  # Lazy import from optional 'full' extra

    creators_by_handle: dict[str, dict[str, Any]] = {}
    session_kwargs: dict[str, Any] = {
        "ms_tokens": [ms_token],
        "num_sessions": 1,
        "sleep_after": 3,
    }
    if proxy_url:
        session_kwargs["proxies"] = [{"server": proxy_url}]

    async with TikTokApi() as api:
        await api.create_sessions(**session_kwargs)
        for kw in keywords[:3]:
            tag_name = kw.strip().lstrip("#@").replace(" ", "")
            hashtag = api.hashtag(name=tag_name)
            async for video in hashtag.videos(count=max(10, limit * 2)):
                data = video.as_dict
                author = data.get("author", {})
                author_stats = data.get("authorStats", {})
                handle = author.get("uniqueId")
                if not handle or handle in creators_by_handle:
                    continue
                followers = int(author_stats.get("followerCount", 0) or 0)
                if followers < min_followers or followers > max_followers:
                    continue

                v_stats = data.get("stats", {})
                views = int(v_stats.get("playCount", 0) or 0)
                likes = int(v_stats.get("diggCount", 0) or 0)
                comments = int(v_stats.get("commentCount", 0) or 0)
                er = round(((likes + comments) / max(followers, 1)) * 100.0, 2)
                nickname = author.get("nickname") or handle

                creators_by_handle[handle] = {
                    "platform": "tiktok",
                    "handle": handle,
                    "display_name": nickname,
                    "first_name": nickname.split()[0] if nickname.split() else handle,
                    "profile_url": f"https://www.tiktok.com/@{handle}",
                    "niche": kw.strip().lower().replace(" ", "-"),
                    "country_guess": "US",
                    "followers": followers,
                    "avg_views": views,
                    "engagement_rate": er,
                    "bio": author.get("signature") or "",
                    "links": [],
                    "email": None,
                    "email_source": None,
                    "posts": [
                        {
                            "external_id": str(data.get("id", "")),
                            "title": (data.get("desc") or "TikTok video")[:140],
                            "caption": data.get("desc") or "",
                            "url": f"https://www.tiktok.com/@{handle}/video/{data.get('id', '')}",
                            "views": views,
                            "likes": likes,
                            "comments": comments,
                            "published_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                        }
                    ],
                    "is_demo": False,
                }
                if len(creators_by_handle) >= limit:
                    break
            if len(creators_by_handle) >= limit:
                break

    return list(creators_by_handle.values())


def discover_tiktok_creators(
    keywords: list[str],
    min_followers: int = 5000,
    max_followers: int = 500000,
    limit: int = 10,
    conn: sqlite3.Connection | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Discover TikTok creators by hashtag/keyword with lazy TikTokApi import and fallback."""
    cfg = settings or get_settings()
    cache_key = make_cache_key(
        "tiktok",
        {
            "keywords": sorted(k.strip().lower() for k in keywords),
            "min_followers": min_followers,
            "max_followers": max_followers,
            "limit": limit,
            "live": bool(cfg.tiktok_ms_token and not cfg.is_demo),
        },
    )

    if conn is not None:
        cached_payload = cache_get(conn, cache_key)
        if cached_payload is not None:
            return {
                "creators": cached_payload,
                "mode": "live" if (cfg.tiktok_ms_token and not cfg.is_demo) else "demo",
                "cached": True,
                "message": f"Loaded {len(cached_payload)} TikTok creators from cache.",
            }

    if not cfg.tiktok_ms_token or cfg.is_demo:
        creators = _build_demo_tiktok_creators(keywords, min_followers, max_followers, limit)
        if conn is not None:
            cache_set(conn, cache_key, "tiktok", creators, ttl_hours=12)
        return {
            "creators": creators,
            "mode": "demo",
            "cached": False,
            "message": "Demo discovery mode (install optional 'full' extra and set TIKTOK_MS_TOKEN to query TikTok live).",
        }

    try:
        import importlib.util

        if importlib.util.find_spec("TikTokApi") is None:
            raise ImportError("TikTokApi not installed")
    except ImportError:
        creators = _build_demo_tiktok_creators(keywords, min_followers, max_followers, limit)
        return {
            "creators": creators,
            "mode": "demo_fallback",
            "cached": False,
            "message": "TikTokApi optional package is not installed. Run `uv pip install -e \".[full]\" && playwright install chromium` for live TikTok scraping.",
        }

    limiter = PLATFORM_LIMITERS["tiktok"]
    if not limiter.allow():
        return {
            "creators": [],
            "mode": "live",
            "cached": False,
            "message": f"TikTok conservative rate limit reached; retry in {limiter.wait_time():.1f}s.",
        }

    creators = asyncio.run(
        _fetch_live_tiktok(
            keywords=keywords,
            min_followers=min_followers,
            max_followers=max_followers,
            limit=limit,
            ms_token=cfg.tiktok_ms_token,
            proxy_url=cfg.discovery_proxy_url,
        )
    )
    if conn is not None:
        cache_set(conn, cache_key, "tiktok", creators, ttl_hours=12)

    return {
        "creators": creators,
        "mode": "live",
        "cached": False,
        "message": f"Discovered {len(creators)} TikTok creators via TikTokApi.",
    }
