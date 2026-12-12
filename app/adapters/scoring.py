"""Creator fit scoring engine with pluggable Ollama LLM brand-safety & niche classifier.

Components (0–100 total score):
- Engagement Rate (0–30 pts)
- Avg Views / Followers Ratio (0–25 pts)
- Niche Keyword Match in bio & recent post captions (0–25 pts)
- Brand Safety & Contactability (0–20 pts)

When `OLLAMA_HOST` is set, optionally calls Ollama (`POST {OLLAMA_HOST}/api/generate`)
to refine niche alignment and detect brand-safety risks; otherwise uses deterministic rules.
"""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.config import Settings, get_settings

NICHE_KEYWORDS: dict[str, list[str]] = {
    "waterproof-jewelry": [
        "jewelry", "jewellery", "gold", "waterproof", "tarnish", "necklace", "hoops",
        "earrings", "bracelet", "stack", "rings", "18k", "dainty", "vermeil", "pendant",
    ],
    "clean-beauty": [
        "beauty", "skincare", "clean", "glow", "serum", "spf", "routine", "makeup",
        "dewy", "hydrating", "lip", "blush", "aesthetic",
    ],
    "grwm-lifestyle": [
        "grwm", "morning", "routine", "vlog", "everyday", "essentials", "favorites",
        "haul", "ootd", "get ready", "lifestyle", "day in",
    ],
    "minimalist-fashion": [
        "capsule", "minimalist", "wardrobe", "outfit", "styling", "chic", "neutral",
        "quiet luxury", "linen", "essentials", "accessories",
    ],
    "coastal-aesthetic": [
        "beach", "ocean", "coastal", "summer", "poolside", "resort", "vacation",
        "sunscreen", "swim", "saltwater", "golden hour",
    ],
    "everyday-luxury": [
        "luxury", "elevated", "timeless", "classic", "editorial", "fine", "polished",
        "investment", "curated", "effortless",
    ],
}

ALL_TARGET_KEYWORDS: set[str] = {kw for kws in NICHE_KEYWORDS.values() for kw in kws}

BRAND_SAFETY_RED_FLAGS: dict[str, str] = {
    "crypto pump": "Speculative crypto promotion detected",
    "gambling": "Gambling/betting promotion detected",
    "casino": "Casino promotion detected",
    "onlyfans": "Adult subscription link detected",
    "18+ only": "Adult content flag",
    "nsfw": "NSFW content flag",
    "replica": "Counterfeit/replica promotion detected",
    "dupe factory": "Counterfeit/replica promotion detected",
    "mlm": "MLM / pyramid recruitment language",
    "dm for promo": "Generic paid promo / shoutout page",
    "follow for follow": "Engagement pod / artificial growth signal",
}

BRAND_SAFETY_CAUTION_FLAGS: dict[str, str] = {
    "giveaway spam": "Heavy giveaway-only engagement risk",
    "dropship": "Competing dropship reseller signal",
    "amazon storefront only": "High link-aggregator saturation",
}


def _classify_with_ollama(
    text_blob: str,
    niche: str,
    ollama_host: str,
    ollama_model: str,
) -> dict[str, Any] | None:
    prompt = (
        "You are a DTC brand partnerships analyst for a luxury waterproof jewelry & clean beauty brand. "
        "Return strict JSON with keys: niche_fit_score (0-25 int), brand_safety_status ('safe'|'caution'|'flagged'), "
        "flags (array of short strings), reasoning (1 sentence).\n"
        f"Target niche: {niche}\n"
        f"Creator bio & recent captions:\n{text_blob[:1800]}"
    )
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                f"{ollama_host.rstrip('/')}/api/generate",
                json={"model": ollama_model, "prompt": prompt, "stream": False, "format": "json"},
            )
            resp.raise_for_status()
            raw = resp.json().get("response", "")
            parsed = json.loads(raw)
            return {
                "niche_fit_score": max(0, min(25, int(parsed.get("niche_fit_score", 15)))),
                "brand_safety_status": parsed.get("brand_safety_status", "safe"),
                "flags": list(parsed.get("flags", [])),
                "reasoning": str(parsed.get("reasoning", "")),
                "classifier": f"ollama:{ollama_model}",
            }
    except Exception:
        return None


def score_creator(
    creator: dict[str, Any],
    posts: list[dict[str, Any]] | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Compute a transparent 0–100 score and structured breakdown for a creator."""
    followers = max(int(creator.get("followers", 0) or 0), 1)
    avg_views = max(int(creator.get("avg_views", 0) or 0), 0)
    engagement_rate = max(float(creator.get("engagement_rate", 0.0) or 0.0), 0.0)
    niche = str(creator.get("niche") or "waterproof-jewelry").lower()
    email_status = str(creator.get("email_status") or "unknown").lower()

    # If posts are passed, recompute avg views of last 10 posts
    if posts:
        recent = posts[:10]
        if recent:
            avg_views = int(sum(int(p.get("views", 0) or 0) for p in recent) / len(recent))

    view_follower_ratio = round(avg_views / followers, 3)

    # 1. Engagement Rate score (0-30 pts)
    # 6%+ ER gets full 30; scales smoothly across DTC creator benchmarks
    er_score = round(min(30.0, (engagement_rate / 6.0) * 30.0), 1)

    # 2. View / Follower Ratio score (0-25 pts)
    # 0.75+ avg views per follower gets full 25
    vf_score = round(min(25.0, (view_follower_ratio / 0.75) * 25.0), 1)

    # 3. Niche keyword match & brand safety over bio + captions
    captions = " ".join(
        f"{p.get('title', '')} {p.get('caption', '')}" for p in (posts or [])[:10]
    )
    text_blob = f"{creator.get('bio', '')} {captions}".lower()

    niche_terms = set(NICHE_KEYWORDS.get(niche, [])) | ALL_TARGET_KEYWORDS
    matched_keywords = sorted(
        kw for kw in niche_terms if re.search(r"\b" + re.escape(kw) + r"\b", text_blob)
    )

    niche_score = round(min(25.0, 5.0 + len(matched_keywords) * 3.2), 1) if matched_keywords else 4.0

    flags: list[str] = []
    safety_status = "safe"
    for term, reason in BRAND_SAFETY_RED_FLAGS.items():
        if term in text_blob:
            flags.append(reason)
            safety_status = "flagged"
    if safety_status != "flagged":
        for term, reason in BRAND_SAFETY_CAUTION_FLAGS.items():
            if term in text_blob:
                flags.append(reason)
                safety_status = "caution"

    # Suspiciously low views compared to follower count (possible dead/purchased audience)
    if followers >= 25000 and view_follower_ratio < 0.04:
        flags.append("Very low views-to-followers ratio (<4%) — verify audience authenticity")
        if safety_status == "safe":
            safety_status = "caution"

    classifier_used = "rule_based"
    llm_note = ""

    cfg = settings or get_settings()
    if cfg.ollama_host and not creator.get("is_demo", False):
        llm_result = _classify_with_ollama(text_blob, niche, cfg.ollama_host, cfg.ollama_model)
        if llm_result:
            niche_score = float(llm_result["niche_fit_score"])
            if llm_result["brand_safety_status"] in ("safe", "caution", "flagged"):
                safety_status = llm_result["brand_safety_status"]
            flags = list(dict.fromkeys(flags + llm_result["flags"]))
            classifier_used = llm_result["classifier"]
            llm_note = llm_result["reasoning"]

    # 4. Brand safety & contactability score (0-20 pts)
    if safety_status == "safe":
        safety_points = 14.0
    elif safety_status == "caution":
        safety_points = 7.0
    else:
        safety_points = 0.0

    contact_bonus = 6.0 if email_status == "safe" else (3.0 if email_status == "risky" else 1.0 if creator.get("email") else 0.0)
    safety_contact_score = round(min(20.0, safety_points + contact_bonus), 1)

    total_score = round(min(100.0, max(0.0, er_score + vf_score + niche_score + safety_contact_score)), 1)

    if total_score >= 80:
        tier = "A+ Priority"
    elif total_score >= 65:
        tier = "A Strong Fit"
    elif total_score >= 50:
        tier = "B Test Batch"
    else:
        tier = "C Hold"

    return {
        "score": total_score,
        "tier": tier,
        "view_follower_ratio": view_follower_ratio,
        "brand_safety_status": safety_status,
        "brand_safety_flags": flags,
        "breakdown": {
            "engagement_rate": {"points": er_score, "max": 30, "value": f"{engagement_rate:.2f}%"},
            "view_follower_ratio": {"points": vf_score, "max": 25, "value": f"{view_follower_ratio:.2f}x"},
            "niche_match": {
                "points": niche_score,
                "max": 25,
                "matched_keywords": matched_keywords[:8],
            },
            "brand_safety_and_contact": {
                "points": safety_contact_score,
                "max": 20,
                "safety_status": safety_status,
                "email_status": email_status,
            },
            "classifier": classifier_used,
            "llm_note": llm_note,
        },
    }
