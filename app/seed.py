"""Deterministic demo dataset seeder for Open Creator CRM.

Brand persona: Solmere Studio — an 8-figure DTC waterproof 18k PVD jewelry & clean-beauty
brand scaling micro/mid-tier creator seeding across TikTok, Instagram, and YouTube.
All 250 creators, handles, names, and example.com emails are 100% fictional.

Run manually to reset demo data:
    uv run python -m app.seed
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.adapters.postal_outreach import render_template_step
from app.adapters.scoring import score_creator
from app.config import get_settings
from app.db import get_db, init_db

FIRST_NAMES = [
    "Maya", "Chloe", "Sienna", "Lila", "Hannah", "Tessa", "Elena", "Audrey", "Zoe", "Naomi",
    "Camille", "Maren", "Bianca", "Nora", "Freya", "Iris", "Noelle", "Celine", "Margot", "Eva",
    "Isla", "Ruby", "Vera", "Aria", "Lydia", "Gemma", "Kira", "Phoebe", "Delilah", "Simone",
    "Bryn", "Lola", "Sasha", "Mila", "Talia", "Avery", "Reese", "Skylar", "Cleo", "Rory",
    "Jules", "Clara", "Nadia", "Hazel", "Wren", "Dahlia", "Maeve", "Stella", "Quinn", "Paige",
    "Elise", "Brielle", "Leah", "Kendra", "Sabrina", "Valerie", "Tatum", "Blair", "Sloane", "Kendall",
]

LAST_NAMES = [
    "Mercer", "Vance", "Hollis", "Sloane", "Whitman", "Alvarez", "Delgado", "Sterling", "Calloway", "Benson",
    "Laurent", "Moreau", "Foster", "Sinclair", "Ellis", "Monroe", "Sutton", "Rowe", "Vaughn", "Cole",
    "Hart", "Brooks", "Solis", "Park", "Bennett", "Hayes", "Vega", "Reed", "Cruz", "Marlowe",
    "Prescott", "Langley", "Davenport", "Keller", "Dawson", "Wilder", "Harlow", "Lennox", "Palmer", "Winslow",
    "Carver", "Romero", "Navarro", "Serrano", "Bauer", "Lindholm", "Sorensen", "Kowalski", "Okafor", "Ndiaye",
]

NICHES = [
    "waterproof-jewelry",
    "clean-beauty",
    "grwm-lifestyle",
    "minimalist-fashion",
    "coastal-aesthetic",
    "everyday-luxury",
]

NICHE_BIOS = {
    "waterproof-jewelry": [
        "Everyday 18k gold stacks, waterproof jewelry & tarnish-free wear tests.",
        "Minimalist jewelry lover testing dainty hoops, chains & rings in ocean + gym.",
        "Curating everyday waterproof gold jewelry & elevated casual looks.",
    ],
    "clean-beauty": [
        "Dewy clean beauty routines, SPF obsession & simple gold accessories.",
        "Esthetician-adjacent skincare, hydrating makeup & everyday jewelry staples.",
        "Clean girl beauty edits, glow serums & minimalist ear stacks.",
    ],
    "grwm-lifestyle": [
        "Daily GRWM, morning routines, capsule essentials & gold jewelry favorites.",
        "Get ready with me for pilates, coffee runs & coastal weekend trips.",
        "Realistic everyday vlogs, clean beauty & jewelry I never take off.",
    ],
    "minimalist-fashion": [
        "Neutral capsule wardrobe, effortless linen fits & timeless gold jewelry.",
        "Quiet luxury styling on a real budget — outfits, bags & waterproof hoops.",
        "Minimalist fashion lookbooks, everyday accessories & packing edits.",
    ],
    "coastal-aesthetic": [
        "Saltwater, sunscreen & waterproof gold chains. Coastal summer all year.",
        "Poolside to dinner styling, beach bag essentials & tarnish-free jewelry.",
        "Golden hour coastal living, clean beauty & everyday resort wear.",
    ],
    "everyday-luxury": [
        "Timeless investment staples, elevated accessories & editorial GRWM.",
        "Polished everyday luxury: fine-look waterproof jewelry & neutral beauty.",
        "Curated wardrobe edits, classic hoops & effortless morning routines.",
    ],
}

POST_TITLES = {
    "waterproof-jewelry": [
        "30-day shower & ocean test: waterproof gold jewelry that didn't tarnish",
        "My everyday 18k gold necklace stack (zero green skin)",
        "Dainty hoops + rope chain layering guide for everyday wear",
        "Unboxing my favorite tarnish-free gold pieces for summer",
        "Gym, beach, shower — jewelry I literally never take off",
        "Comparing viral waterproof gold brands so you don't waste money",
    ],
    "clean-beauty": [
        "5-minute dewy clean beauty routine + my everyday gold hoops",
        "Glass skin morning skincare & minimalist accessories GRWM",
        "Clean beauty favorites under $45 + waterproof jewelry edit",
        "Hydrating tinted SPF review & sunlit summer makeup look",
        "What's in my everyday beauty pouch (clean skincare + gold rings)",
        "No-makeup makeup look with effortless pearl earrings",
    ],
    "grwm-lifestyle": [
        "GRWM for pilates, matcha & studio work — everyday gold stack",
        "Sunday reset vlog + refreshing my minimalist jewelry organizer",
        "Get ready with me for a weekend coastal trip (packing edit)",
        "Realistic 7am morning routine & my go-to waterproof necklace",
        "October favorites: clean beauty, linen sets & dainty jewelry",
        "Come shop & style everyday accessories with me",
    ],
    "minimalist-fashion": [
        "10-piece neutral capsule wardrobe styled with 18k gold layers",
        "How jewelry instantly elevates a plain white tee & trousers",
        "Quiet luxury outfit formulas for effortless workdays",
        "Minimalist airport outfit + jewelry that passes TSA & travel",
        "Styling waterproof gold cuffs with monochrome linen looks",
        "Fall capsule essentials & timeless everyday accessories",
    ],
    "coastal-aesthetic": [
        "Poolside to dinner: waterproof jewelry that survives saltwater",
        "My summer beach bag essentials (SPF, lip oil & gold hoops)",
        "Coastal aesthetic GRWM for sunset dinner on the water",
        "Packing 1 carry-on for 7 days by the ocean — jewelry + fits",
        "Golden hour swim & jewelry wear test after 2 weeks at the beach",
        "Effortless coastal summer staples I reach for every morning",
    ],
    "everyday-luxury": [
        "Elevated everyday essentials that look fine-jewelry quality",
        "Timeless gold jewelry stack under $100 — honest wear test",
        "Effortless dinner party GRWM: clean glam & sculptural hoops",
        "My curated jewelry box tour & what held up after 1 year",
        "Classic accessories every minimalist wardrobe actually needs",
        "Testing viral PVD gold pieces for everyday luxury styling",
    ],
}

COUNTRIES = ["US", "US", "US", "US", "CA", "UK", "AU"]

DEFAULT_SEQUENCES = [
    {
        "name": "Waterproof Jewelry Seeding — Micro/Mid Creators",
        "description": "3-step high-converting gifting sequence for 10k–150k jewelry, GRWM & coastal creators.",
        "product_name": "Solmere 18k Waterproof Rope Chain & Pearl Hoop Set",
        "send_window_start": "09:00",
        "send_window_end": "17:00",
        "daily_cap": 45,
        "auto_stop_on_reply": True,
        "steps": [
            {
                "step": 1,
                "delay_days": 0,
                "subject": "Loved \"{recent_video}\" — gifting from Solmere Studio ✨",
                "body": (
                    "Hi {first_name},\n\n"
                    "I just watched \"{recent_video}\" on {handle} and loved your styling — especially how effortless and wearable your everyday edits feel.\n\n"
                    "I'm Maya on the creator team at Solmere Studio. We make 18k PVD waterproof jewelry designed to survive showers, ocean swims, and workouts without tarnishing.\n\n"
                    "We'd love to gift you our bestselling {product} (no strings attached, no posting obligation — we just want it in your rotation). "
                    "If you end up loving it, we can also set up a custom 15% code + 20% commission for your audience.\n\n"
                    "Want me to send a set your way? Just reply with your preferred finish (gold or silver) and shipping address."
                ),
            },
            {
                "step": 2,
                "delay_days": 3,
                "subject": "Re: Loved \"{recent_video}\" — still saving a set for you",
                "body": (
                    "Hey {first_name},\n\n"
                    "Quick bump in case this got buried! We still have a {product} set aside for {handle} in this week's creator drop.\n\n"
                    "Zero pressure to post — most of our favorite creator partners started by wearing the pieces in the shower and gym for two weeks first.\n\n"
                    "Should I ship one out to you this week?"
                ),
            },
            {
                "step": 3,
                "delay_days": 7,
                "subject": "Closing the loop — {product}",
                "body": (
                    "Hi {first_name},\n\n"
                    "Last note from me so I don't crowd your inbox! If gifting isn't on your radar right now, totally understand.\n\n"
                    "If you ever want to try the {product} for an upcoming GRWM or travel vlog, just reply anytime and I'll rush a box over.\n\n"
                    "Wishing you a great week,\nMaya"
                ),
            },
        ],
    },
    {
        "name": "Clean Beauty & GRWM — High-ER TikTok/IG Drop",
        "description": "Fast 3-step outreach targeting high-engagement clean beauty & morning-routine creators.",
        "product_name": "Solmere Dewy Essentials + Everyday Huggie Trio",
        "send_window_start": "10:00",
        "send_window_end": "16:30",
        "daily_cap": 35,
        "auto_stop_on_reply": True,
        "steps": [
            {
                "step": 1,
                "delay_days": 0,
                "subject": "Quick gifting note for {first_name} ({handle})",
                "body": (
                    "Hey {first_name},\n\n"
                    "Your recent post \"{recent_video}\" popped up on our team's radar — your clean aesthetic fits Solmere Studio to a T.\n\n"
                    "We're sending out our {product} to 30 creators this month and would love to include you. No mandatory deliverables, just genuine gifting.\n\n"
                    "Can I grab the best address to send your box?"
                ),
            },
            {
                "step": 2,
                "delay_days": 4,
                "subject": "Re: Quick gifting note for {first_name} ({handle})",
                "body": (
                    "Hi {first_name},\n\n"
                    "Following up before we lock Friday's seeding batch! Would love to get the {product} in your hands to test alongside your daily routine.\n\n"
                    "Reply with a quick yes + shipping details if you're in!"
                ),
            },
            {
                "step": 3,
                "delay_days": 8,
                "subject": "Last check-in from Solmere Studio",
                "body": (
                    "Hey {first_name},\n\n"
                    "I'll close the loop here — thank you for creating such great content on {handle}. Reach out anytime if you'd like to collaborate later this season!"
                ),
            },
        ],
    },
]

DEMO_PRODUCTS = [
    ("Solmere 18k Waterproof Rope Chain & Pearl Hoop Set", "SLM-ROPE-18K-SET", 28.5),
    ("Solmere Everyday Huggie & Herringbone Stack", "SLM-HUG-HERR-18K", 26.0),
    ("Solmere Coastal Cuffs & Signet Ring Box", "SLM-COAST-CUFF-BOX", 32.0),
    ("Solmere Dewy Essentials + Everyday Huggie Trio", "SLM-DEWY-TRIO-SET", 29.0),
]


def seed_demo_data(db_path: Path | None = None, reset: bool = True, count: int = 250) -> dict[str, int]:
    """Seed deterministic fictional demo dataset (fixed random seed=42)."""
    init_db(db_path)
    rng = random.Random(42)
    cfg = get_settings()
    base_now = datetime(2026, 12, 11, 16, 0, 0, tzinfo=timezone.utc)

    with get_db(db_path) as conn:
        if reset:
            for tbl in (
                "timeline_events",
                "outbox_messages",
                "sequence_enrollments",
                "seeding_requests",
                "creator_posts",
                "discovery_jobs",
                "discovery_cache",
                "sequences",
                "creators",
            ):
                conn.execute(f"DELETE FROM {tbl}")
            conn.execute("DELETE FROM sqlite_sequence")
        else:
            existing = conn.execute("SELECT COUNT(*) AS cnt FROM creators").fetchone()["cnt"]
            if existing > 0:
                return {"creators": int(existing), "seeded": 0}

        # 1. Insert 2 default sequences
        seq_ids: list[int] = []
        for s_idx, seq in enumerate(DEFAULT_SEQUENCES):
            created_ts = (base_now - timedelta(days=45 - s_idx * 10)).isoformat()
            cur = conn.execute(
                """
                INSERT INTO sequences (
                    name, description, product_name, steps_json,
                    send_window_start, send_window_end, daily_cap,
                    auto_stop_on_reply, active, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    seq["name"],
                    seq["description"],
                    seq["product_name"],
                    json.dumps(seq["steps"]),
                    seq["send_window_start"],
                    seq["send_window_end"],
                    seq["daily_cap"],
                    1 if seq["auto_stop_on_reply"] else 0,
                    1,
                    created_ts,
                    created_ts,
                ),
            )
            seq_ids.append(int(cur.lastrowid))

        # 2. Insert 3 realistic historical discovery jobs
        demo_jobs = [
            ("tiktok", ["waterproof jewelry", "#tarnishfreejewelry", "#goldstack"], 10000, 250000, 95, 22),
            ("instagram", ["minimalist jewelry", "clean beauty", "@coastalstyle"], 8000, 200000, 80, 18),
            ("youtube", ["waterproof jewelry review", "everyday gold jewelry", "grwm routine"], 5000, 300000, 75, 14),
        ]
        for plat, kws, min_f, max_f, found_c, days_ago in demo_jobs:
            ts = (base_now - timedelta(days=days_ago)).isoformat()
            conn.execute(
                """
                INSERT INTO discovery_jobs (
                    platform, keywords_json, min_followers, max_followers,
                    status, mode, found_count, new_count, cached, message, created_at, completed_at
                ) VALUES (?, ?, ?, ?, 'completed', 'demo', ?, ?, 0, ?, ?, ?)
                """,
                (
                    plat,
                    json.dumps(kws),
                    min_f,
                    max_f,
                    found_c,
                    found_c,
                    f"Initial Solmere Studio discovery run across {plat}.",
                    ts,
                    ts,
                ),
            )

        # Stage distribution for 250 creators:
        # found: 105, contacted: 58, replied: 28, agreed: 19, seeded: 22, posted: 18 (sum = 250)
        stage_pool = (
            ["posted"] * 18
            + ["seeded"] * 22
            + ["agreed"] * 19
            + ["replied"] * 28
            + ["contacted"] * 58
            + ["found"] * max(0, count - 145)
        )[:count]
        rng.shuffle(stage_pool)

        # Platform distribution: tiktok 95, instagram 80, youtube 75
        platform_pool = (["tiktok"] * 95 + ["instagram"] * 80 + ["youtube"] * 75)[:count]
        rng.shuffle(platform_pool)

        used_handles: set[tuple[str, str]] = set()
        outbox_count = 0
        seeding_count = 0

        for idx in range(count):
            platform = platform_pool[idx]
            stage = stage_pool[idx]
            niche = NICHES[idx % len(NICHES)]
            fn = FIRST_NAMES[(idx * 7 + rng.randint(0, 5)) % len(FIRST_NAMES)]
            ln = LAST_NAMES[(idx * 11 + rng.randint(0, 7)) % len(LAST_NAMES)]
            display_name = f"{fn} {ln}"

            # Generate unique handle per platform
            suffix = ""
            while True:
                base_handle = rng.choice([
                    f"{fn.lower()}.{ln.lower()}",
                    f"{fn.lower()}{ln.lower()[:5]}",
                    f"{fn.lower()}_styles",
                    f"styledby{fn.lower()}",
                    f"{fn.lower()}glow",
                    f"{fn.lower()}everyday",
                ])
                handle = f"{base_handle}{suffix}"
                if (platform, handle) not in used_handles:
                    used_handles.add((platform, handle))
                    break
                suffix = str(rng.randint(10, 999))

            # Realistic DTC micro/mid/macro follower distribution
            tier_roll = rng.random()
            if tier_roll < 0.52:
                followers = rng.randint(8500, 48000)  # Micro sweet spot
            elif tier_roll < 0.84:
                followers = rng.randint(48000, 185000)  # Mid-tier
            else:
                followers = rng.randint(185000, 520000)  # Macro

            # Higher performance bias for creators who progressed further in the pipeline
            stage_boost = {"found": 0.0, "contacted": 0.08, "replied": 0.16, "agreed": 0.22, "seeded": 0.25, "posted": 0.32}[stage]

            if platform == "tiktok":
                vf_ratio = round(rng.uniform(0.28, 1.35) + stage_boost * 0.45, 3)
                er = round(rng.uniform(3.2, 9.8) + stage_boost * 2.2, 2)
                profile_url = f"https://www.tiktok.com/@{handle}"
                link_url = f"https://beacons.example.com/{handle}"
            elif platform == "instagram":
                vf_ratio = round(rng.uniform(0.16, 0.72) + stage_boost * 0.25, 3)
                er = round(rng.uniform(1.8, 6.2) + stage_boost * 1.4, 2)
                profile_url = f"https://www.instagram.com/{handle}/"
                link_url = f"https://ltk.example.com/{handle}"
            else:
                vf_ratio = round(rng.uniform(0.22, 0.88) + stage_boost * 0.3, 3)
                er = round(rng.uniform(2.2, 6.8) + stage_boost * 1.6, 2)
                profile_url = f"https://youtube.com/@{handle}"
                link_url = f"https://linktr.example.com/{handle}"

            # Sprinkle a few low-performing or brand-safety flagged accounts in 'found'
            is_flagged_demo = stage == "found" and idx % 37 == 0
            if is_flagged_demo:
                vf_ratio = round(rng.uniform(0.015, 0.035), 3)
                er = round(rng.uniform(0.4, 1.1), 2)

            avg_views = max(450, int(followers * vf_ratio))

            # Email & verification status (always RFC 2606 example.* domains)
            if stage != "found":
                # Creators past 'found' must have a reachable email
                email_status = "safe" if rng.random() < 0.88 else "risky"
                email_prefix = f"{fn.lower()}.{ln.lower()}" if email_status == "safe" else f"mgmt.{fn.lower()}"
                email = f"{email_prefix}@creator-demo.example.com"
                email_source = f"{platform}_bio"
            else:
                e_roll = rng.random()
                if e_roll < 0.54:
                    email_status = "safe"
                    email = f"{fn.lower()}.{ln.lower()}@creator-demo.example.com"
                    email_source = f"{platform}_bio"
                elif e_roll < 0.72:
                    email_status = "risky"
                    email = f"info.{fn.lower()}@talent-demo.example.org"
                    email_source = "link_in_bio"
                elif e_roll < 0.82:
                    email_status = "invalid"
                    email = f"bounced.{fn.lower()}@old-agency.example.net"
                    email_source = f"{platform}_bio"
                elif e_roll < 0.90:
                    email_status = "unknown"
                    email = f"hello.{handle[:12]}@creator-demo.example.com"
                    email_source = "link_in_bio"
                else:
                    email_status = "unknown"
                    email = None
                    email_source = None

            bio_base = rng.choice(NICHE_BIOS[niche])
            if is_flagged_demo:
                bio = f"DM for promo & giveaway spam collabs. Follow for follow! {email or ''}".strip()
            else:
                contact_tail = f" PR & Collabs: {email}" if email else " DM for gifting"
                bio = f"{bio_base}{contact_tail}"

            # Build 6 recent posts per creator
            posts: list[dict[str, Any]] = []
            title_pool = POST_TITLES[niche]
            for p_i in range(6):
                p_title = title_pool[(idx + p_i) % len(title_pool)]
                p_views = max(300, int(avg_views * rng.uniform(0.62, 1.58)))
                p_likes = max(12, int(p_views * (er / 100.0) * rng.uniform(0.75, 1.15)))
                p_comments = max(2, int(p_likes * rng.uniform(0.025, 0.075)))
                pub_dt = base_now - timedelta(days=(p_i + 1) * rng.randint(3, 7) + rng.randint(0, 3))
                posts.append(
                    {
                        "external_id": f"{platform}_{idx}_{p_i}",
                        "title": p_title,
                        "caption": f"{p_title} #{niche.replace('-', '')} #solmerestyle #grwm",
                        "url": f"{profile_url.rstrip('/')}/post/{idx}_{p_i}",
                        "views": p_views,
                        "likes": p_likes,
                        "comments": p_comments,
                        "published_at": pub_dt.isoformat(),
                    }
                )

            avg_views = int(sum(p["views"] for p in posts) / len(posts))

            creator_draft = {
                "followers": followers,
                "avg_views": avg_views,
                "engagement_rate": er,
                "niche": niche,
                "bio": bio,
                "email": email,
                "email_status": email_status,
                "is_demo": True,
            }
            score_res = score_creator(creator_draft, posts=posts, settings=cfg)

            email_verification = {
                "email": email,
                "status": email_status,
                "provider": "demo_verifier" if email else "none",
                "syntax_valid": bool(email),
                "mx_found": email_status in ("safe", "risky"),
                "disposable": False,
                "role_account": bool(email and (email.startswith("info.") or email.startswith("mgmt."))),
                "details": (
                    "Verified deliverable (demo dataset — RFC 2606 example domain)."
                    if email_status == "safe"
                    else "Role/agency catch-all inbox (demo dataset)."
                    if email_status == "risky"
                    else "Mailbox rejected / invalid (demo dataset)."
                    if email_status == "invalid"
                    else "Not yet verified."
                ),
            }

            unsub_token = hashlib.sha256(f"solmere-unsub-{idx}-{handle}".encode()).hexdigest()[:24]
            created_days_ago = rng.randint(4, 52)
            created_at = (base_now - timedelta(days=created_days_ago)).isoformat()
            updated_at = (base_now - timedelta(days=rng.randint(0, min(created_days_ago, 12)))).isoformat()

            # Attribution metrics for posted & seeded creators
            discount_code = None
            attributed_views = 0
            attributed_orders = 0
            attributed_revenue = 0.0
            seeding_cost = 0.0

            if stage in ("seeded", "posted"):
                seeding_cost = round(rng.uniform(26.0, 44.0) + 8.5, 2)  # COGS + shipping
            if stage == "posted":
                discount_code = f"{fn.upper()[:6]}15"
                attributed_views = max(8500, int(avg_views * rng.uniform(1.1, 3.4)))
                # Strong 8-figure DTC seeding winners mixed with moderate posts
                conv_orders = max(4, int((attributed_views / 1000.0) * rng.uniform(0.35, 1.35)))
                aov = rng.uniform(74.0, 118.0)
                attributed_orders = conv_orders
                attributed_revenue = round(conv_orders * aov, 2)

            krayin_lead_id = f"local-lead-{idx + 1}" if stage != "found" else None
            krayin_synced_at = updated_at if krayin_lead_id else None

            cur = conn.execute(
                """
                INSERT INTO creators (
                    platform, handle, display_name, first_name, profile_url, avatar_seed,
                    niche, country_guess, followers, avg_views, engagement_rate, view_follower_ratio,
                    bio, links_json, email, email_source, email_status, email_verification_json,
                    score, score_breakdown_json, brand_safety_status, brand_safety_flags_json,
                    stage, krayin_lead_id, krayin_synced_at, discount_code,
                    attributed_views, attributed_orders, attributed_revenue, seeding_cost,
                    unsubscribed, unsubscribe_token, notes, is_demo, created_at, updated_at
                ) VALUES (
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    0, ?, ?, 1, ?, ?
                )
                """,
                (
                    platform,
                    handle,
                    display_name,
                    fn,
                    profile_url,
                    f"{fn[0]}{ln[0]}".upper(),
                    niche,
                    rng.choice(COUNTRIES),
                    followers,
                    avg_views,
                    er,
                    score_res["view_follower_ratio"],
                    bio,
                    json.dumps([link_url]),
                    email,
                    email_source,
                    email_status,
                    json.dumps(email_verification),
                    score_res["score"],
                    json.dumps(score_res["breakdown"]),
                    score_res["brand_safety_status"],
                    json.dumps(score_res["brand_safety_flags"]),
                    stage,
                    krayin_lead_id,
                    krayin_synced_at,
                    discount_code,
                    attributed_views,
                    attributed_orders,
                    attributed_revenue,
                    seeding_cost,
                    unsub_token,
                    f"High-fit {niche.replace('-', ' ')} creator for Q4/Q1 Solmere gifting wave." if score_res["score"] >= 75 else "",
                    created_at,
                    updated_at,
                ),
            )
            creator_id = int(cur.lastrowid)

            # Insert creator posts
            for p in posts:
                conn.execute(
                    """
                    INSERT INTO creator_posts (
                        creator_id, external_id, title, caption, url, views, likes, comments, published_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        creator_id,
                        p["external_id"],
                        p["title"],
                        p["caption"],
                        p["url"],
                        p["views"],
                        p["likes"],
                        p["comments"],
                        p["published_at"],
                    ),
                )

            # Timeline: discovered
            conn.execute(
                """
                INSERT INTO timeline_events (creator_id, event_type, summary, metadata_json, created_at)
                VALUES (?, 'discovered', ?, ?, ?)
                """,
                (
                    creator_id,
                    f"Discovered on {platform.title()} in {niche} ({followers:,} followers, score {score_res['score']}/100)",
                    json.dumps({"platform": platform, "score": score_res["score"]}),
                    created_at,
                ),
            )

            # Outreach enrollment + outbox messages for contacted/replied/agreed/seeded/posted
            if stage != "found" and email:
                seq_idx = 0 if niche in ("waterproof-jewelry", "coastal-aesthetic", "everyday-luxury") else 1
                seq_id = seq_ids[seq_idx]
                seq_def = DEFAULT_SEQUENCES[seq_idx]
                has_replied = stage in ("replied", "agreed", "seeded", "posted")
                enroll_status = "replied" if has_replied else "active"
                stop_reason = "auto_stopped_on_reply" if has_replied else None
                enroll_dt = base_now - timedelta(days=rng.randint(3, min(created_days_ago, 36)))

                ecur = conn.execute(
                    """
                    INSERT INTO sequence_enrollments (
                        sequence_id, creator_id, current_step, status, stop_reason, enrolled_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        seq_id,
                        creator_id,
                        1 if has_replied else rng.choice([1, 2]),
                        enroll_status,
                        stop_reason,
                        enroll_dt.isoformat(),
                        updated_at,
                    ),
                )
                enrollment_id = int(ecur.lastrowid)

                creator_ctx = {
                    "first_name": fn,
                    "display_name": display_name,
                    "handle": handle,
                    "unsubscribe_token": unsub_token,
                }
                recent_title = posts[0]["title"]

                # Step 1 always sent (dry_run or replied)
                step1 = seq_def["steps"][0]
                subj1, body1 = render_template_step(
                    step1["subject"], step1["body"], creator_ctx, recent_title, seq_def["product_name"], cfg
                )
                sent1_dt = enroll_dt + timedelta(hours=2)
                reply_dt = (sent1_dt + timedelta(hours=rng.randint(4, 38))).isoformat() if has_replied else None
                reply_snippet = (
                    rng.choice([
                        "OMG yes!! I've been looking for waterproof gold hoops that don't tarnish in the ocean. Sending my address now!",
                        "Hi Maya! Would love to try the Rope Chain set — gold finish please. Happy to share if I love it!",
                        "Yes please! Loved the look of Solmere pieces. Here's my studio address for the seeding box.",
                    ])
                    if has_replied
                    else None
                )
                conn.execute(
                    """
                    INSERT INTO outbox_messages (
                        creator_id, sequence_id, enrollment_id, step_number,
                        to_email, from_email, subject, body_text,
                        status, provider, scheduled_for, sent_at, replied_at, reply_snippet, created_at
                    ) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, 'dry_run_outbox', ?, ?, ?, ?, ?)
                    """,
                    (
                        creator_id,
                        seq_id,
                        enrollment_id,
                        email,
                        cfg.sender_email,
                        subj1,
                        body1,
                        "replied" if has_replied else "dry_run",
                        sent1_dt.isoformat(),
                        sent1_dt.isoformat(),
                        reply_dt,
                        reply_snippet,
                        enroll_dt.isoformat(),
                    ),
                )
                outbox_count += 1

                # Step 2: stopped if replied, otherwise dry_run or queued
                step2 = seq_def["steps"][1]
                subj2, body2 = render_template_step(
                    step2["subject"], step2["body"], creator_ctx, recent_title, seq_def["product_name"], cfg
                )
                sched2 = (sent1_dt + timedelta(days=step2["delay_days"])).isoformat()
                if has_replied:
                    st2 = "stopped_on_reply"
                    s2_sent = None
                elif rng.random() < 0.45:
                    st2 = "dry_run"
                    s2_sent = sched2
                else:
                    st2 = "queued"
                    s2_sent = None
                conn.execute(
                    """
                    INSERT INTO outbox_messages (
                        creator_id, sequence_id, enrollment_id, step_number,
                        to_email, from_email, subject, body_text,
                        status, provider, scheduled_for, sent_at, created_at
                    ) VALUES (?, ?, ?, 2, ?, ?, ?, ?, ?, 'dry_run_outbox', ?, ?, ?)
                    """,
                    (
                        creator_id,
                        seq_id,
                        enrollment_id,
                        email,
                        cfg.sender_email,
                        subj2,
                        body2,
                        st2,
                        sched2,
                        s2_sent,
                        enroll_dt.isoformat(),
                    ),
                )
                outbox_count += 1

                conn.execute(
                    """
                    INSERT INTO timeline_events (creator_id, event_type, summary, metadata_json, created_at)
                    VALUES (?, 'outreach', ?, ?, ?)
                    """,
                    (
                        creator_id,
                        f"Enrolled in '{seq_def['name']}' (Step 1 recorded in Dry-Run Outbox)",
                        json.dumps({"sequence_id": seq_id}),
                        sent1_dt.isoformat(),
                    ),
                )
                if has_replied and reply_dt:
                    conn.execute(
                        """
                        INSERT INTO timeline_events (creator_id, event_type, summary, metadata_json, created_at)
                        VALUES (?, 'reply', ?, ?, ?)
                        """,
                        (
                            creator_id,
                            "Creator replied — sequence auto-stopped",
                            json.dumps({"snippet": reply_snippet}),
                            reply_dt,
                        ),
                    )

            # Seeding draft order requests for agreed/seeded/posted
            if stage in ("agreed", "seeded", "posted"):
                prod_name, sku, cogs = DEMO_PRODUCTS[idx % len(DEMO_PRODUCTS)]
                seed_status = "pending_approval" if stage == "agreed" else "shipped"
                addr_status = "confirmed" if stage in ("seeded", "posted") else "confirmed_awaiting_approval"
                conn.execute(
                    """
                    INSERT INTO seeding_requests (
                        creator_id, product_name, sku, estimated_cogs,
                        shipping_address_status, status, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        creator_id,
                        prod_name,
                        sku,
                        cogs,
                        addr_status,
                        seed_status,
                        "Manual fulfillment approval required (no live Shopify API call).",
                        updated_at,
                        updated_at,
                    ),
                )
                seeding_count += 1

            if stage == "posted":
                conn.execute(
                    """
                    INSERT INTO timeline_events (creator_id, event_type, summary, metadata_json, created_at)
                    VALUES (?, 'posted', ?, ?, ?)
                    """,
                    (
                        creator_id,
                        f"Creator posted organic feature ({attributed_views:,} views, code {discount_code}, ${attributed_revenue:,.0f} attributed revenue)",
                        json.dumps({
                            "code": discount_code,
                            "views": attributed_views,
                            "orders": attributed_orders,
                            "revenue": attributed_revenue,
                        }),
                        updated_at,
                    ),
                )

    return {
        "creators": count,
        "sequences": len(DEFAULT_SEQUENCES),
        "outbox_messages": outbox_count,
        "seeding_requests": seeding_count,
    }


def ensure_seeded_if_empty(db_path: Path | None = None) -> bool:
    """Auto-seed demo data on first start when DB is empty and running in demo mode."""
    init_db(db_path)
    cfg = get_settings()
    with get_db(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) AS cnt FROM creators").fetchone()["cnt"]
    if count == 0 and cfg.is_demo:
        seed_demo_data(db_path=db_path, reset=True)
        return True
    return False


if __name__ == "__main__":
    summary = seed_demo_data(reset=True)
    print(
        f"✅ Seeded Open Creator CRM demo database: "
        f"{summary['creators']} creators, {summary['sequences']} sequences, "
        f"{summary['outbox_messages']} outbox messages, {summary['seeding_requests']} seeding requests."
    )
