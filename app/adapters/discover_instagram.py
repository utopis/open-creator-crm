"""Instagram public profile discovery via instaloader (public metadata only, low rate limit).

Upstream repo: https://github.com/instaloader/instaloader (MIT)
Uses `Profile.from_username` for public profile metadata only with strict rate limiting
and SQLite caching. Never hits live Instagram endpoints in demo mode.
"""

from __future__ import annotations

import hashlib
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from app.adapters.rate_limit import PLATFORM_LIMITERS, cache_get, cache_set, make_cache_key
from app.config import Settings, get_settings


def _build_demo_instagram_creators(
    keywords: list[str],
    min_followers: int,
    max_followers: int,
    limit: int,
) -> list[dict[str, Any]]:
    seed_int = int(
        hashlib.sha256(f"ig:{','.join(sorted(keywords))}:{min_followers}:{max_followers}".encode()).hexdigest()[:8],
        16,
    )
    rng = random.Random(seed_int)
    first_names = [
        "Elena", "Sophia", "Hannah", "Celine", "Margot", "Eva", "Bianca", "Simone", "Olivia", "Aria",
        "Isla", "Ruby", "Vera", "Lila",
    ]
    last_names = [
        "Laurent", "Moreau", "Foster", "Sinclair", "Ellis", "Monroe", "Sutton", "Rowe", "Vaughn", "Cole",
    ]
    kw_primary = (keywords[0] if keywords else "waterproof jewelry").strip().lstrip("#@")
    slug_kw = "".join(c for c in kw_primary.lower() if c.isalnum())[:12] or "style"

    low = max(1000, min_followers)
    high = max(low + 5000, min(max_followers, 650000))
    now = datetime.now(timezone.utc)
    results: list[dict[str, Any]] = []

    for i in range(min(limit, 10)):
        fn = first_names[(seed_int + i) % len(first_names)]
        ln = last_names[(seed_int + i * 5) % len(last_names)]
        handle = f"{fn.lower()}_{ln.lower()[:5]}_{slug_kw[:4]}{rng.randint(1, 9)}"
        followers = rng.randint(low, high)
        vf_ratio = round(rng.uniform(0.18, 0.72), 3)
        avg_views = max(600, int(followers * vf_ratio))
        er = round(rng.uniform(2.1, 6.4), 2)
        email = f"{fn.lower()}@{ln.lower()}studio.example.com" if rng.random() < 0.8 else None

        posts = []
        for p in range(6):
            p_views = max(500, int(avg_views * rng.uniform(0.65, 1.45)))
            p_likes = int(followers * (er / 100.0) * rng.uniform(0.75, 1.25))
            p_comments = max(3, int(p_likes * rng.uniform(0.025, 0.07)))
            title = rng.choice([
                f"Golden hour styling with {kw_primary} ✨",
                f"Everyday minimalist jewelry stack ({kw_primary})",
                f"Poolside to dinner: waterproof pieces I never take off",
                f"Clean aesthetic beauty + {kw_primary} flatlay",
                f"Weekend getaway packing edit — {kw_primary}",
            ])
            posts.append(
                {
                    "external_id": f"ig_{handle}_{p}",
                    "title": title,
                    "caption": f"{title} #minimalistjewelry #{slug_kw} #coastalstyle",
                    "url": f"https://www.instagram.com/p/demo_{handle}_{p}/",
                    "views": p_views,
                    "likes": p_likes,
                    "comments": p_comments,
                    "published_at": (now - timedelta(days=(p + 1) * 4)).replace(microsecond=0).isoformat(),
                }
            )

        results.append(
            {
                "platform": "instagram",
                "handle": handle,
                "display_name": f"{fn} {ln}",
                "first_name": fn,
                "profile_url": f"https://www.instagram.com/{handle}/",
                "niche": "minimalist-fashion" if "fashion" in kw_primary.lower() else "waterproof-jewelry",
                "country_guess": rng.choice(["US", "US", "UK", "CA", "AU"]),
                "followers": followers,
                "avg_views": avg_views,
                "engagement_rate": er,
                "bio": f"Minimalist {kw_primary} & coastal living. Inquiries: {email or 'DM for collabs'}",
                "links": [f"https://ltk.example.com/{handle}"],
                "email": email,
                "email_source": "instagram_bio" if email else None,
                "posts": posts,
                "is_demo": True,
            }
        )
    return results


def discover_instagram_profiles(
    keywords: list[str],
    min_followers: int = 5000,
    max_followers: int = 500000,
    limit: int = 10,
    conn: sqlite3.Connection | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Fetch public Instagram profile metadata using instaloader.Profile.from_username.

    Pass @handles in `keywords` for live lookup (public metadata only, strictly rate limited).
    In demo mode, generates deterministic sample profiles without making external calls.
    """
    cfg = settings or get_settings()
    cache_key = make_cache_key(
        "instagram",
        {
            "keywords": sorted(k.strip().lower() for k in keywords),
            "min_followers": min_followers,
            "max_followers": max_followers,
            "limit": limit,
            "live": not cfg.is_demo,
        },
    )

    if conn is not None:
        cached_payload = cache_get(conn, cache_key)
        if cached_payload is not None:
            return {
                "creators": cached_payload,
                "mode": "live" if not cfg.is_demo else "demo",
                "cached": True,
                "message": f"Loaded {len(cached_payload)} Instagram profiles from cache.",
            }

    # In demo mode, never hit Instagram externally.
    if cfg.is_demo:
        creators = _build_demo_instagram_creators(keywords, min_followers, max_followers, limit)
        if conn is not None:
            cache_set(conn, cache_key, "instagram", creators, ttl_hours=24)
        return {
            "creators": creators,
            "mode": "demo",
            "cached": False,
            "message": "Demo discovery mode (public Instaloader metadata runs live when DEMO_MODE=false or live keys are configured; pass @handles for direct lookup).",
        }

    limiter = PLATFORM_LIMITERS["instagram"]
    if not limiter.allow():
        return {
            "creators": [],
            "mode": "live",
            "cached": False,
            "message": f"Instagram strict anonymous rate limit active; retry in {limiter.wait_time():.1f}s.",
        }

    import instaloader

    loader = instaloader.Instaloader(
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        save_metadata=False,
        quiet=True,
    )
    if cfg.instagram_session_user and cfg.instagram_session_file:
        try:
            loader.load_session_from_file(cfg.instagram_session_user, cfg.instagram_session_file)
        except Exception:
            pass

    creators: list[dict[str, Any]] = []
    # Treat keywords starting with @ (or single-token usernames) as handles for Profile.from_username
    candidate_handles = [
        k.strip().lstrip("@")
        for k in keywords
        if k.strip() and " " not in k.strip()
    ][: min(limit, 5)]

    for handle in candidate_handles:
        try:
            profile = instaloader.Profile.from_username(loader.context, handle)
            followers = int(profile.followers or 0)
            if followers < min_followers or followers > max_followers:
                continue

            posts: list[dict[str, Any]] = []
            for idx, post in enumerate(profile.get_posts()):
                if idx >= 10:
                    break
                views = int(getattr(post, "video_view_count", 0) or 0)
                likes = int(getattr(post, "likes", 0) or 0)
                comments = int(getattr(post, "comments", 0) or 0)
                caption = (post.caption or "")[:400]
                posts.append(
                    {
                        "external_id": post.shortcode,
                        "title": (caption.splitlines()[0] if caption else f"Post {post.shortcode}")[:120],
                        "caption": caption,
                        "url": f"https://www.instagram.com/p/{post.shortcode}/",
                        "views": views or int(likes * 8),
                        "likes": likes,
                        "comments": comments,
                        "published_at": post.date_utc.replace(tzinfo=timezone.utc).isoformat(),
                    }
                )

            if posts:
                avg_views = int(sum(p["views"] for p in posts) / len(posts))
                avg_eng = sum(p["likes"] + p["comments"] for p in posts) / len(posts)
                er = round((avg_eng / max(followers, 1)) * 100.0, 2)
            else:
                avg_views = 0
                er = 0.0

            full_name = profile.full_name or handle
            links = [profile.external_url] if profile.external_url else []
            creators.append(
                {
                    "platform": "instagram",
                    "handle": handle,
                    "display_name": full_name,
                    "first_name": full_name.split()[0] if full_name.split() else handle,
                    "profile_url": f"https://www.instagram.com/{handle}/",
                    "niche": "waterproof-jewelry",
                    "country_guess": "US",
                    "followers": followers,
                    "avg_views": avg_views,
                    "engagement_rate": er,
                    "bio": profile.biography or "",
                    "links": links,
                    "email": None,
                    "email_source": None,
                    "posts": posts,
                    "is_demo": False,
                }
            )
        except Exception:
            continue

    if conn is not None:
        cache_set(conn, cache_key, "instagram", creators, ttl_hours=24)

    return {
        "creators": creators,
        "mode": "live",
        "cached": False,
        "message": f"Fetched {len(creators)} public Instagram profiles via Instaloader.",
    }
