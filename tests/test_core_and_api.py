"""Unit & integration tests for Open Creator CRM backend and core calculations."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.adapters.email_verifier import extract_contacts, verify_email
from app.adapters.krayin_crm import map_krayin_stage
from app.adapters.postal_outreach import build_canspam_footer, compute_scheduled_timestamp, render_template_step
from app.adapters.rate_limit import TokenBucketRateLimiter
from app.adapters.scoring import score_creator
from app.config import mask_value, save_env_updates
from app.main import app
from app.seed import seed_demo_data


@pytest.fixture(scope="module")
def test_client(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("data") / "test_creator_crm.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_file}"
    os.environ["DEMO_MODE"] = "true"
    seed_demo_data(db_path=db_file, reset=True, count=60)
    with TestClient(app) as client:
        yield client


# ── Core Unit Tests ─────────────────────────────────────────────────────


def test_extract_contacts_parses_standard_and_obfuscated_emails():
    bio = (
        "Everyday waterproof 18k gold jewelry ✨ "
        "Collabs: Maya.Studio@creator-demo.example.com or booking [at] agency-demo [dot] example.org "
        "Link: https://linktr.example.com/mayastudio"
    )
    res = extract_contacts(bio=bio, fetch_links=False)
    assert "maya.studio@creator-demo.example.com" in res["emails"]
    assert "booking@agency-demo.example.org" in res["emails"]
    assert res["primary_email"] == "maya.studio@creator-demo.example.com"
    assert "https://linktr.example.com/mayastudio" in res["links"]


def test_verify_email_syntax_disposable_and_demo_domains():
    assert verify_email("not-an-email")["status"] == "invalid"
    assert verify_email("test@mailinator.com")["status"] == "invalid"
    assert verify_email("test@mailinator.com")["disposable"] is True
    assert verify_email("maya.mercer@creator-demo.example.com")["status"] == "safe"
    assert verify_email("info.maya@creator-demo.example.com")["status"] == "risky"
    assert verify_email("bounced.maya@creator-demo.example.com")["status"] == "invalid"


def test_score_creator_breakdown_and_brand_safety():
    strong_creator = {
        "followers": 45000,
        "avg_views": 38000,
        "engagement_rate": 6.4,
        "niche": "waterproof-jewelry",
        "bio": "Everyday waterproof 18k gold hoops, dainty necklace stacks & clean beauty GRWM.",
        "email": "maya@creator-demo.example.com",
        "email_status": "safe",
        "is_demo": True,
    }
    posts = [
        {"title": "30-day waterproof gold jewelry shower test", "caption": "#gold #jewelry #grwm", "views": 42000},
        {"title": "Everyday dainty earrings & skincare routine", "caption": "#skincare #earrings", "views": 36000},
    ]
    res = score_creator(strong_creator, posts=posts)
    assert res["score"] >= 80.0
    assert res["brand_safety_status"] == "safe"
    assert res["brand_safety_flags"] == []
    assert res["view_follower_ratio"] == round(39000 / 45000, 3)
    assert res["breakdown"]["engagement_rate"]["points"] == 30.0
    assert res["breakdown"]["view_follower_ratio"]["points"] == 25.0

    flagged_creator = {
        "followers": 80000,
        "avg_views": 1200,
        "engagement_rate": 0.6,
        "niche": "waterproof-jewelry",
        "bio": "DM for promo! Follow for follow and crypto pump signals.",
        "email": None,
        "email_status": "unknown",
        "is_demo": True,
    }
    flagged_res = score_creator(flagged_creator, posts=[])
    assert flagged_res["brand_safety_status"] == "flagged"
    assert len(flagged_res["brand_safety_flags"]) >= 2
    assert flagged_res["score"] < 35.0


def test_outreach_template_rendering_includes_canspam_footer():
    creator = {
        "first_name": "Sienna",
        "display_name": "Sienna Vance",
        "handle": "siennavance",
        "unsubscribe_token": "tok_abc123",
    }
    subj, body = render_template_step(
        subject_template='Loved "{recent_video}" — {first_name}',
        body_template="Hey {first_name} ({handle}), want to try {product}?",
        creator=creator,
        recent_video_title="Ocean test gold hoops",
        product_name="Solmere Rope Chain",
    )
    assert subj == 'Loved "Ocean test gold hoops" — Sienna'
    assert "@siennavance" in body
    assert "Solmere Rope Chain" in body
    assert "/api/unsubscribe/tok_abc123" in body
    footer = build_canspam_footer("tok_abc123")
    assert "Unsubscribe" in footer


def test_schedule_window_rate_limiter_and_krayin_stage_mapping():
    ts = compute_scheduled_timestamp(delay_days=3, send_window_start="09:00", send_window_end="17:00")
    assert "T" in ts
    assert map_krayin_stage("Interested") == "replied"
    assert map_krayin_stage("Shipped") == "seeded"
    assert map_krayin_stage("Won") == "agreed"

    limiter = TokenBucketRateLimiter(rate_per_minute=60.0, burst=2)
    assert limiter.allow() is True
    assert limiter.allow() is True
    assert limiter.allow() is False
    assert limiter.wait_time() > 0


def test_mask_and_save_env_updates(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text("YOUTUBE_API_KEY=\nPORT=8106\n", encoding="utf-8")
    saved = save_env_updates(
        {"YOUTUBE_API_KEY": "AIzaDemoTestKey123456", "PORT": "9999"},  # PORT not in managed UI keys
        env_path=env_file,
    )
    assert saved == ["YOUTUBE_API_KEY"]
    content = env_file.read_text(encoding="utf-8")
    assert "YOUTUBE_API_KEY=AIzaDemoTestKey123456" in content
    assert mask_value("AIzaDemoTestKey123456", secret=True).startswith("AIz")
    assert "•" in mask_value("AIzaDemoTestKey123456", secret=True)
    # Clean env var from process after test
    os.environ.pop("YOUTUBE_API_KEY", None)


# ── API Endpoint Tests ──────────────────────────────────────────────────


def test_health_and_stats_endpoints(test_client: TestClient):
    resp = test_client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["mode"] == "demo"
    assert data["creators_count"] == 60
    assert isinstance(data["integrations"], list)
    assert len(data["integrations"]) >= 6

    stats = test_client.get("/api/stats")
    assert stats.status_code == 200
    sdata = stats.json()
    assert sdata["kpis"]["creators_found"] == 60
    assert sdata["kpis"]["verified_emails"] > 0
    assert sdata["kpis"]["attributed_revenue"] > 0
    assert sdata["kpis"]["roi_multiple"] > 0
    assert len(sdata["pipeline_funnel"]) == 6


def test_creators_search_filters_and_csv_export(test_client: TestClient):
    res = test_client.get("/api/creators?platform=tiktok&min_score=40&limit=20")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] > 0
    assert all(c["platform"] == "tiktok" for c in body["creators"])
    assert all(c["score"] >= 40 for c in body["creators"])

    csv_res = test_client.get("/api/creators?format=csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    lines = csv_res.text.strip().splitlines()
    assert len(lines) == 61  # header + 60 creators
    assert "handle" in lines[0] and "email_status" in lines[0]


def test_discover_job_and_caching(test_client: TestClient):
    payload = {
        "platform": "youtube",
        "keywords": ["waterproof jewelry", "gold hoops"],
        "min_followers": 5000,
        "max_followers": 200000,
        "limit": 4,
    }
    first = test_client.post("/api/discover", json=payload)
    assert first.status_code == 200
    j1 = first.json()
    assert j1["job"]["found_count"] == 4
    assert j1["job"]["mode"] == "demo"
    assert j1["job"]["cached"] is False

    second = test_client.post("/api/discover", json=payload)
    assert second.status_code == 200
    j2 = second.json()
    assert j2["job"]["cached"] is True


def test_creator_actions_verify_rescore_stage_seeding_crm_and_gdpr_delete(test_client: TestClient):
    # Create a fresh creator to exercise full lifecycle
    created = test_client.post(
        "/api/creators",
        json={
            "platform": "instagram",
            "handle": "test_solmere_creator",
            "display_name": "Lila Mercer",
            "niche": "waterproof-jewelry",
            "followers": 32000,
            "avg_views": 18000,
            "engagement_rate": 5.4,
            "bio": "Waterproof 18k gold jewelry & clean beauty. Collabs: lila.mercer@creator-demo.example.com",
        },
    )
    assert created.status_code == 200
    cid = created.json()["creator"]["id"]

    # Verify email
    v_res = test_client.post(f"/api/creators/{cid}/verify-email")
    assert v_res.status_code == 200
    assert v_res.json()["verification"]["status"] == "safe"

    # Rescore
    r_res = test_client.post(f"/api/creators/{cid}/rescore")
    assert r_res.status_code == 200
    assert r_res.json()["scoring"]["score"] > 50

    # Sync CRM
    crm_res = test_client.post(f"/api/creators/{cid}/sync-crm")
    assert crm_res.status_code == 200
    assert crm_res.json()["sync"]["synced"] is True

    # Webhook update stage to agreed
    wh_res = test_client.post(
        "/api/webhooks/krayin",
        json={"creator_id": cid, "stage": "replied", "event": "lead.stage_updated"},
    )
    assert wh_res.status_code == 200
    assert wh_res.json()["stage"] == "replied"

    # Patch stage to agreed -> auto-creates manual seeding draft request
    p_res = test_client.patch(f"/api/creators/{cid}", json={"stage": "agreed"})
    assert p_res.status_code == 200
    detail = test_client.get(f"/api/creators/{cid}").json()
    assert len(detail["seeding_requests"]) >= 1

    # Sequences enroll -> dry-run outbox -> simulate reply -> auto-stop
    seqs = test_client.get("/api/sequences").json()["sequences"]
    seq_id = seqs[0]["id"]
    enr = test_client.post(f"/api/sequences/{seq_id}/enroll", json={"creator_ids": [cid]})
    assert enr.status_code == 200
    assert enr.json()["enrolled_count"] == 1
    msg_id = enr.json()["messages"][0]["id"]
    assert enr.json()["messages"][0]["status"] == "dry_run"

    rep = test_client.post(f"/api/outbox/{msg_id}/simulate-reply", json={"reply_snippet": "Yes please!"})
    assert rep.status_code == 200
    assert rep.json()["stopped_followups"] >= 1

    # One-click CAN-SPAM unsubscribe
    token = detail["creator"]["unsubscribe_token"]
    unsub = test_client.get(f"/api/unsubscribe/{token}")
    assert unsub.status_code == 200
    assert "unsubscribed" in unsub.text.lower()

    # GDPR delete-on-request purge
    del_res = test_client.delete(f"/api/creators/{cid}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "purged"
    assert test_client.get(f"/api/creators/{cid}").status_code == 404


def test_pipeline_outbox_seeding_csv_exports(test_client: TestClient):
    for url in [
        "/api/pipeline?format=csv",
        "/api/outbox?format=csv",
        "/api/seeding?format=csv",
    ]:
        resp = test_client.get(url)
        assert resp.status_code == 200
        assert "text/csv" in resp.headers["content-type"]
        assert len(resp.text.strip().splitlines()) >= 2


# ── Adversarial Input Validation & Hole-Patch Regression Tests ──────────


def test_bad_inputs_return_4xx_not_500(test_client: TestClient):
    # Discover: min_followers > max_followers, whitespace keywords, invalid platform
    assert (
        test_client.post(
            "/api/discover",
            json={"platform": "youtube", "keywords": ["jewelry"], "min_followers": 500000, "max_followers": 1000},
        ).status_code
        == 422
    )
    assert (
        test_client.post(
            "/api/discover",
            json={"platform": "youtube", "keywords": ["   "]},
        ).status_code
        == 422
    )
    assert (
        test_client.post(
            "/api/discover",
            json={"platform": "snapchat", "keywords": ["jewelry"]},
        ).status_code
        == 422
    )

    # CreatorCreate: blank display_name, @-only handle, malformed email
    assert (
        test_client.post(
            "/api/creators",
            json={"platform": "tiktok", "handle": "@@@", "display_name": "Valid Name"},
        ).status_code
        == 422
    )
    assert (
        test_client.post(
            "/api/creators",
            json={"platform": "tiktok", "handle": "valid_handle", "display_name": "   "},
        ).status_code
        == 422
    )
    assert (
        test_client.post(
            "/api/creators",
            json={
                "platform": "tiktok",
                "handle": "valid_handle",
                "display_name": "Valid Name",
                "email": "not-an-email",
            },
        ).status_code
        == 422
    )

    # Invalid export format
    for url in [
        "/api/creators?format=xml",
        "/api/pipeline?format=xml",
        "/api/outbox?format=xml",
        "/api/seeding?format=xml",
    ]:
        assert test_client.get(url).status_code == 422

    # Nonexistent resources return 404
    assert test_client.get("/api/creators/999999").status_code == 404
    assert test_client.patch("/api/creators/999999", json={"stage": "replied"}).status_code == 404
    assert test_client.delete("/api/creators/999999").status_code == 404
    assert test_client.post("/api/outbox/999999/simulate-reply").status_code == 404
    assert test_client.get("/api/unsubscribe/nonexistent-token-xyz").status_code == 404

    # Krayin webhook with no identifier returns 400
    assert test_client.post("/api/webhooks/krayin", json={"stage": "replied"}).status_code == 400


def test_patch_null_fields_and_extract_contacts_and_seeding_lifecycle(test_client: TestClient):
    created = test_client.post(
        "/api/creators",
        json={
            "platform": "youtube",
            "handle": "@qa_patch_creator",
            "display_name": "QA Patch Creator",
            "bio": "Waterproof gold jewelry lover. Collabs: qa.patch@creator-demo.example.com https://linktr.example.com/qapatch",
        },
    )
    assert created.status_code == 200
    cid = created.json()["creator"]["id"]

    # Null on NOT NULL fields must return 422, not 500
    assert test_client.patch(f"/api/creators/{cid}", json={"stage": None}).status_code == 422
    assert test_client.patch(f"/api/creators/{cid}", json={"notes": None}).status_code == 422

    # Extract contacts endpoint
    ext = test_client.post(f"/api/creators/{cid}/extract-contacts")
    assert ext.status_code == 200
    assert "qa.patch@creator-demo.example.com" in ext.json()["extracted"]["emails"]

    # Updating email resets verification status & payload
    upd = test_client.patch(
        f"/api/creators/{cid}",
        json={"email": "new.qa@creator-demo.example.com", "notes": "Verified manual edit"},
    )
    assert upd.status_code == 200
    assert upd.json()["creator"]["email"] == "new.qa@creator-demo.example.com"
    assert upd.json()["creator"]["email_status"] == "unknown"
    assert upd.json()["creator"]["email_verification"] == {}

    # Seeding create + null patch rejection + approve -> ship lifecycle
    s_create = test_client.post(
        f"/api/creators/{cid}/seeding",
        json={"product_name": "Test Set", "sku": "TST-01", "estimated_cogs": 25.0, "notes": "QA"},
    )
    assert s_create.status_code == 200
    req_id = s_create.json()["seeding_request"]["id"]

    assert test_client.patch(f"/api/seeding/{req_id}", json={"status": None}).status_code == 422
    assert test_client.patch(f"/api/seeding/{req_id}", json={"status": "approved"}).status_code == 200
    shipped = test_client.patch(f"/api/seeding/{req_id}", json={"status": "shipped"})
    assert shipped.status_code == 200
    assert shipped.json()["seeding_request"]["status"] == "shipped"

    # Cleanup
    assert test_client.delete(f"/api/creators/{cid}").status_code == 200


def test_sequence_validation_safe_braces_and_preview_404(test_client: TestClient):
    # Invalid send window rejected with 422
    bad_win = test_client.post(
        "/api/sequences",
        json={
            "name": "Bad Window Seq",
            "send_window_start": "25:99",
            "send_window_end": "17:00",
            "steps": [{"step": 1, "delay_days": 0, "subject": "Hi", "body": "Hello"}],
        },
    )
    assert bad_win.status_code == 422

    # Schedule helper also safely falls back if called directly with bad window
    ts = compute_scheduled_timestamp(delay_days=1, send_window_start="25:99", send_window_end="99:99")
    assert "T" in ts

    # Stray braces in template must NOT crash preview with 500
    created = test_client.post(
        "/api/sequences",
        json={
            "name": "Brace Safety Seq",
            "send_window_start": "09:00",
            "send_window_end": "17:00",
            "steps": [
                {
                    "step": 1,
                    "delay_days": 0,
                    "subject": "Hi {first_name} {unclosed",
                    "body": "Testing {handle} with stray } and {} and {0} and {product}",
                }
            ],
        },
    )
    assert created.status_code == 200
    seq_id = created.json()["sequence"]["id"]

    # Null fields on PATCH return 422, not 500
    assert test_client.patch(f"/api/sequences/{seq_id}", json={"name": None}).status_code == 422
    assert test_client.patch(f"/api/sequences/{seq_id}", json={"steps": []}).status_code == 422

    # Preview with empty body works and safely renders stray braces
    prev = test_client.post(f"/api/sequences/{seq_id}/preview")
    assert prev.status_code == 200
    assert "{unclosed" in prev.json()["subject"]
    assert "{}" in prev.json()["body_text"]

    # Preview with nonexistent creator_id returns 404
    assert test_client.post(f"/api/sequences/{seq_id}/preview", json={"creator_id": 999999}).status_code == 404

    # Cleanup
    assert test_client.delete(f"/api/sequences/{seq_id}").status_code == 200


def test_settings_validation_prevents_bricking_app(test_client: TestClient):
    res = test_client.post(
        "/api/settings",
        json={"values": {"DEFAULT_DAILY_MAILBOX_CAP": "not-a-number"}},
    )
    assert res.status_code == 422

    res2 = test_client.post(
        "/api/settings",
        json={"values": {"DEFAULT_SEND_WINDOW_START": "29:00", "REACHER_URL": "ftp://invalid"}},
    )
    assert res2.status_code == 422

    # Health still works cleanly
    assert test_client.get("/api/health").status_code == 200


def test_unsubscribe_escapes_html_and_default_simulate_reply(test_client: TestClient):
    created = test_client.post(
        "/api/creators",
        json={
            "platform": "instagram",
            "handle": "xss<b>test</b>",
            "display_name": "XSS Test",
            "bio": "No email here",
        },
    )
    assert created.status_code == 200
    creator = created.json()["creator"]
    unsub = test_client.get(f"/api/unsubscribe/{creator['unsubscribe_token']}")
    assert unsub.status_code == 200
    assert "<b>test</b>" not in unsub.text
    assert "&lt;b&gt;test&lt;/b&gt;" in unsub.text

    # Cleanup
    assert test_client.delete(f"/api/creators/{creator['id']}").status_code == 200

    # Outbox simulate-reply accepts empty body
    msgs = test_client.get("/api/outbox?status=dry_run&limit=1").json()["messages"]
    if msgs:
        mid = msgs[0]["id"]
        assert test_client.post(f"/api/outbox/{mid}/simulate-reply").status_code == 200
        assert test_client.post(f"/api/outbox/{mid}/simulate-reply", json={"reply_snippet": "   "}).status_code == 422
