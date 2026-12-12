"""YouTube creator discovery via google-api-python-client with quota-aware caching.

Upstream repo: https://github.com/googleapis/google-api-python-client (Apache-2.0)
Quota note: `search.list` costs 100 units per call (out of 10,000 free units/day).
Results are cached in SQLite (`discovery_cache`) for 24 hours by default.
Never makes outbound network calls unless `YOUTUBE_API_KEY` is configured.
"""

from __future__ import annotations

import hashlib
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from app.adapters.rate_limit import PLATFORM_LIMITERS, cache_get, cache_set, make_cache_key
from app.config import Settings, get_settings


def _build_demo_youtube_creators(
    keywords: list[str],
    min_followers: int,
    max_followers: int,
    limit: int,
) -> list[dict[str, Any]]:
    seed_int = int(
        hashlib.sha256(f"yt:{','.join(sorted(keywords))}:{min_followers}:{max_followers}".encode()).hexdigest()[:8],
        16,
    )
    rng = random.Random(seed_int)
    first_names = [
        "Clara", "Nadia", "Tessa", "Sienna", "Audrey", "Maren", "Lydia", "Gemma", "Kira", "Camille",
        "Naomi", "Phoebe", "Iris", "Freya", "Noelle", "Delilah",
    ]
    last_names = [
        "Vance", "Mercer", "Hollis", "Bramwell", "Kensington", "Sloane", "Whitman", "Alvarez",
        "Delgado", "Sterling", "Calloway", "Benson",
    ]
    kw_primary = (keywords[0] if keywords else "waterproof jewelry").strip().lstrip("#@")
    slug_kw = "".join(c for c in kw_primary.lower() if c.isalnum())[:12] or "jewelry"

    low = max(1000, min_followers)
    high = max(low + 5000, min(max_followers, 800000))
    now = datetime.now(timezone.utc)
    results: list[dict[str, Any]] = []

    for i in range(min(limit, 12)):
        fn = first_names[(seed_int + i) % len(first_names)]
        ln = last_names[(seed_int + i * 3) % len(last_names)]
        handle = f"{fn.lower()}{ln.lower()[:4]}{slug_kw[:5]}{rng.randint(10, 99)}"
        followers = rng.randint(low, high)
        vf_ratio = round(rng.uniform(0.22, 0.85), 3)
        avg_views = max(800, int(followers * vf_ratio))
        er = round(rng.uniform(2.4, 7.2), 2)
        email = f"{fn.lower()}.{ln.lower()}@creator-demo.example.com" if rng.random() < 0.82 else None

        posts = []
        for p in range(6):
            p_views = max(400, int(avg_views * rng.uniform(0.65, 1.55)))
            p_likes = int(p_views * (er / 100.0) * rng.uniform(0.75, 1.15))
            p_comments = max(4, int(p_likes * rng.uniform(0.03, 0.08)))
            title = rng.choice([
                f"Testing {kw_primary} in the shower for 30 days (honest review)",
                f"Everyday gold stack & {kw_primary} favorites | GRWM",
                f"Minimalist capsule jewelry haul — {kw_primary} edition",
                f"My morning clean beauty + {kw_primary} routine",
                f"What I actually wear on beach trips ({kw_primary} wear test)",
            ])
            posts.append(
                {
                    "external_id": f"yt_{handle}_{p}",
                    "title": title,
                    "caption": f"Sharing my honest review on {kw_primary}. #jewelry #grwm #{slug_kw}",
                    "url": f"https://youtube.com/watch?v=demo_{handle}_{p}",
                    "views": p_views,
                    "likes": p_likes,
                    "comments": p_comments,
                    "published_at": (now - timedelta(days=(p + 1) * 6)).replace(microsecond=0).isoformat(),
                }
            )

        results.append(
            {
                "platform": "youtube",
                "handle": handle,
                "display_name": f"{fn} {ln}",
                "first_name": fn,
                "profile_url": f"https://youtube.com/@{handle}",
                "niche": "waterproof-jewelry" if "jewel" in kw_primary.lower() else "clean-beauty",
                "country_guess": rng.choice(["US", "US", "US", "CA", "UK", "AU"]),
                "followers": followers,
                "avg_views": avg_views,
                "engagement_rate": er,
                "bio": (
                    f"Everyday {kw_primary}, clean beauty & capsule wardrobe lookbooks. "
                    f"New videos every Sunday. Collabs: {email or 'DM on IG'}"
                ),
                "links": [f"https://linktr.example.com/{handle}"],
                "email": email,
                "email_source": "youtube_about" if email else None,
                "posts": posts,
                "is_demo": True,
            }
        )
    return results


def discover_youtube_channels(
    keywords: list[str],
    min_followers: int = 5000,
    max_followers: int = 500000,
    limit: int = 10,
    conn: sqlite3.Connection | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Discover YouTube channels matching keywords using google-api-python-client.

    Returns dict with keys: `creators`, `mode`, `cached`, `message`.
    """
    cfg = settings or get_settings()
    cache_key = make_cache_key(
        "youtube",
        {
            "keywords": sorted(k.strip().lower() for k in keywords),
            "min_followers": min_followers,
            "max_followers": max_followers,
            "limit": limit,
            "live": bool(cfg.youtube_api_key and not cfg.is_demo),
        },
    )

    if conn is not None:
        cached_payload = cache_get(conn, cache_key)
        if cached_payload is not None:
            return {
                "creators": cached_payload,
                "mode": "live" if (cfg.youtube_api_key and not cfg.is_demo) else "demo",
                "cached": True,
                "message": f"Loaded {len(cached_payload)} YouTube creators from quota-saving cache.",
            }

    # Never hit live external APIs when key is unset or demo mode is forced.
    if not cfg.youtube_api_key or cfg.is_demo:
        creators = _build_demo_youtube_creators(keywords, min_followers, max_followers, limit)
        if conn is not None:
            cache_set(conn, cache_key, "youtube", creators, ttl_hours=24)
        return {
            "creators": creators,
            "mode": "demo",
            "cached": False,
            "message": "Demo discovery mode (set YOUTUBE_API_KEY in Settings to query YouTube Data API v3 live).",
        }

    limiter = PLATFORM_LIMITERS["youtube"]
    if not limiter.allow():
        return {
            "creators": [],
            "mode": "live",
            "cached": False,
            "message": f"YouTube rate limit reached; retry in {limiter.wait_time():.1f}s.",
        }

    from googleapiclient.discovery import build

    youtube = build("youtube", "v3", developerKey=cfg.youtube_api_key, cache_discovery=False)
    channel_ids: list[str] = []
    seen_ids: set[str] = set()
    per_kw = max(5, min(25, limit))

    for kw in keywords[:5]:
        search_resp = (
            youtube.search()
            .list(part="snippet", type="channel", q=kw, maxResults=per_kw, order="relevance")
            .execute()
        )
        for item in search_resp.get("items", []):
            cid = item.get("id", {}).get("channelId")
            if cid and cid not in seen_ids:
                seen_ids.add(cid)
                channel_ids.append(cid)

    creators: list[dict[str, Any]] = []
    if channel_ids:
        channels_resp = (
            youtube.channels()
            .list(
                part="snippet,statistics,contentDetails",
                id=",".join(channel_ids[:50]),
            )
            .execute()
        )
        for ch in channels_resp.get("items", []):
            snippet = ch.get("snippet", {})
            stats = ch.get("statistics", {})
            followers = int(stats.get("subscriberCount", 0) or 0)
            if followers < min_followers or followers > max_followers:
                continue

            custom_url = (snippet.get("customUrl") or ch["id"]).lstrip("@")
            title = snippet.get("title") or custom_url
            first_name = title.split()[0] if title.split() else custom_url
            bio = snippet.get("description") or ""
            country = snippet.get("country") or "US"

            # Pull last 10 uploads from the channel's uploads playlist (cheap: 1 unit per call).
            posts: list[dict[str, Any]] = []
            uploads_pl = ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
            if uploads_pl:
                try:
                    pl_resp = (
                        youtube.playlistItems()
                        .list(part="snippet,contentDetails", playlistId=uploads_pl, maxResults=10)
                        .execute()
                    )
                    vid_ids = [
                        it["contentDetails"]["videoId"]
                        for it in pl_resp.get("items", [])
                        if it.get("contentDetails", {}).get("videoId")
                    ]
                    if vid_ids:
                        vids_resp = (
                            youtube.videos()
                            .list(part="snippet,statistics", id=",".join(vid_ids))
                            .execute()
                        )
                        for v in vids_resp.get("items", []):
                            v_snip = v.get("snippet", {})
                            v_stats = v.get("statistics", {})
                            posts.append(
                                {
                                    "external_id": v["id"],
                                    "title": v_snip.get("title", "Untitled video"),
                                    "caption": (v_snip.get("description") or "")[:400],
                                    "url": f"https://youtube.com/watch?v={v['id']}",
                                    "views": int(v_stats.get("viewCount", 0) or 0),
                                    "likes": int(v_stats.get("likeCount", 0) or 0),
                                    "comments": int(v_stats.get("commentCount", 0) or 0),
                                    "published_at": v_snip.get("publishedAt")
                                    or datetime.now(timezone.utc).isoformat(),
                                }
                            )
                except Exception:
                    pass

            if posts:
                avg_views = int(sum(p["views"] for p in posts) / len(posts))
                avg_eng = sum(p["likes"] + p["comments"] for p in posts) / len(posts)
                er = round((avg_eng / max(followers, 1)) * 100.0, 2)
            else:
                total_views = int(stats.get("viewCount", 0) or 0)
                vid_count = max(int(stats.get("videoCount", 1) or 1), 1)
                avg_views = int(total_views / vid_count)
                er = 2.5

            creators.append(
                {
                    "platform": "youtube",
                    "handle": custom_url,
                    "display_name": title,
                    "first_name": first_name,
                    "profile_url": f"https://youtube.com/@{custom_url}",
                    "niche": keywords[0].strip().lower().replace(" ", "-"),
                    "country_guess": country,
                    "followers": followers,
                    "avg_views": avg_views,
                    "engagement_rate": er,
                    "bio": bio,
                    "links": [],
                    "email": None,
                    "email_source": None,
                    "posts": posts,
                    "is_demo": False,
                }
            )
            if len(creators) >= limit:
                break

    if conn is not None:
        cache_set(conn, cache_key, "youtube", creators, ttl_hours=24)

    return {
        "creators": creators,
        "mode": "live",
        "cached": False,
        "message": f"Discovered {len(creators)} YouTube channels via YouTube Data API v3.",
    }
