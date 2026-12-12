---
name: open-creator-crm
description: Operate Open Creator CRM locally via its FastAPI REST API to discover YouTube/TikTok/Instagram creators, extract and verify contact emails, score niche fit, manage the seeding Kanban pipeline, and enroll creators in CAN-SPAM compliant outreach sequences.
---

# Open Creator CRM — Agent Operator Skill

Use this skill to boot, configure, and automate **Open Creator CRM** (`http://localhost:8106`) directly through its local REST API.

## 1. Boot & Health Check

```bash
./start.sh
```

- Default URL: `http://localhost:8106` (override via `PORT` in `.env`)
- Health check:

```bash
curl -s http://localhost:8106/api/health | python3 -m json.tool
```

Expect `"status": "ok"`, `"mode": "demo"` or `"live"`, `creators_count`, and per-integration readiness (`youtube`, `tiktok`, `instagram`, `reacher`, `ollama`, `krayin`, `postal`).

---

## 2. Live REST API Reference

All endpoints are served at `http://localhost:8106`.

### Health, Settings & Demo Reset
- `GET /api/health` — app health, mode, database engine, creator count, integration statuses
- `GET /api/settings` — effective mode, masked `.env` entries, integration statuses, compliance reminders
- `POST /api/settings` — validate & persist `.env` updates (`values` object)
  ```bash
  curl -s -X POST http://localhost:8106/api/settings \
    -H "Content-Type: application/json" \
    -d '{"values":{"YOUTUBE_API_KEY":"AIza...","SENDER_NAME":"Alex — Brand Partnerships","SENDER_EMAIL":"outreach@brandmail.com","SENDER_PHYSICAL_ADDRESS":"548 Market St, San Francisco, CA 94104"}}'
  ```
- `POST /api/demo/reset` — reset the 250-creator fictional demo dataset

### Creator Discovery
- `POST /api/discover` — discover creators on `youtube`, `tiktok`, or `instagram`, auto-extract contacts, verify email, and score fit
  ```bash
  curl -s -X POST http://localhost:8106/api/discover \
    -H "Content-Type: application/json" \
    -d '{"platform":"youtube","keywords":["clean beauty routine","grwm skincare"],"min_followers":5000,"max_followers":250000,"limit":10}'
  ```
- `GET /api/discover/jobs` — list recent discovery job history

### Creators, Contact Verification & Scoring
- `GET /api/creators` — filter, sort, paginate, or export CSV (`format=csv`)
  - Query params: `platform`, `min_followers`, `max_followers`, `min_er`, `max_er`, `min_score`, `max_score`, `stage`, `email_status`, `niche`, `brand_safety`, `search`, `sort_by` (default `score`), `sort_dir` (`desc`), `limit` (1–500), `offset`, `format` (`json` | `csv`)
  ```bash
  curl -s "http://localhost:8106/api/creators?platform=tiktok&min_score=75&email_status=safe&limit=25"
  ```
- `POST /api/creators` — manually add a creator
  ```bash
  curl -s -X POST http://localhost:8106/api/creators \
    -H "Content-Type: application/json" \
    -d '{"platform":"instagram","handle":"glowwithmaya","display_name":"Maya Lin","niche":"clean-beauty","followers":42000,"avg_views":18500,"engagement_rate":4.8,"bio":"Clean skincare & UGC | maya@example.com"}'
  ```
- `GET /api/creators/{creator_id}` — full creator profile, recent posts, timeline events, outbox history, seeding drafts
- `PATCH /api/creators/{creator_id}` — update `stage`, `email`, `notes`, `niche`, `discount_code`, `attributed_views`, `attributed_orders`, `attributed_revenue`, `seeding_cost`
- `DELETE /api/creators/{creator_id}` — 1-click GDPR purge of a creator and associated records
- `POST /api/creators/{creator_id}/extract-contacts` — re-run bio & link-in-bio email extraction
- `POST /api/creators/{creator_id}/verify-email` — verify email via Reacher or built-in syntax + disposable + `dnspython` MX check
- `POST /api/creators/{creator_id}/rescore` — recalculate 0–100 fit score & brand safety (Ollama or rule-based)
- `POST /api/creators/{creator_id}/sync-crm` — push creator as a lead to external Krayin CRM

### Pipeline, Seeding Drafts & Webhooks
- `GET /api/pipeline` — Kanban board grouped by stage (`found`, `contacted`, `replied`, `agreed`, `seeded`, `posted`)
- `GET /api/seeding` — list manual-approval product seeding draft requests
- `POST /api/creators/{creator_id}/seeding` — create a seeding draft request (never places unsolicited Shopify orders)
  ```bash
  curl -s -X POST http://localhost:8106/api/creators/1/seeding \
    -H "Content-Type: application/json" \
    -d '{"product_name":"18k Waterproof Rope Chain Set","sku":"SLM-ROPE-18K","estimated_cogs":28.0,"notes":"Creator confirmed gold finish"}'
  ```
- `PATCH /api/seeding/{request_id}` — update seeding `status` (`pending_approval`, `approved`, `shipped`, `cancelled`), `shipping_address_status`, or `notes`
- `POST /api/webhooks/krayin` — receive stage updates from Krayin CRM (verifies `X-Krayin-Signature` when `KRAYIN_WEBHOOK_SECRET` is set)

### Outreach Sequences, Outbox & Compliance
- `GET /api/sequences` — list outreach sequences
- `POST /api/sequences` — create a 1–5 step outreach sequence with merge tags (`{first_name}`, `{handle}`, `{recent_video}`, `{product}`)
  ```bash
  curl -s -X POST http://localhost:8106/api/sequences \
    -H "Content-Type: application/json" \
    -d '{"name":"Q4 Clean Beauty Seeding","product_name":"Hydra Barrier Serum","send_window_start":"09:00","send_window_end":"17:00","daily_cap":40,"auto_stop_on_reply":true,"steps":[{"step":1,"delay_days":0,"subject":"Loved your {recent_video}, {first_name}!","body":"Hi {first_name}, we would love to gift you our {product} with zero strings attached."}]}'
  ```
- `GET /api/sequences/{sequence_id}` — sequence details
- `PATCH /api/sequences/{sequence_id}` — update sequence settings or steps
- `DELETE /api/sequences/{sequence_id}` — delete a sequence
- `POST /api/sequences/{sequence_id}/preview` — preview rendered email + mandatory CAN-SPAM footer (`{"creator_id": 1, "step_number": 1}`)
- `POST /api/sequences/{sequence_id}/enroll` — enroll creators (`{"creator_ids": [1, 2, 3]}`); sends via Postal if live or writes safely to local Dry-Run Outbox
- `GET /api/outbox` — inspect scheduled, dry-run, sent, and replied messages
- `POST /api/outbox/{message_id}/simulate-reply` — simulate a creator reply (triggers `auto_stop_on_reply` and advances stage to `replied`)
- `GET /api/unsubscribe/{token}` / `POST /api/unsubscribe/{token}` — one-click CAN-SPAM unsubscribe handler

### Analytics
- `GET /api/stats` — pipeline funnel, reply/post rates, attributed revenue, ROI, and cohort breakdown

---

## 3. Environment Variables & Connecting Live Accounts

Edit `.env` or call `POST /api/settings`:

| Variable | Default | What It Unlocks & How to Connect |
|---|---|---|
| `PORT` / `HOST` / `APP_BASE_URL` | `8106` / `0.0.0.0` / `http://localhost:8106` | Server bind address & unsubscribe link base URL |
| `DATABASE_URL` | `sqlite:///./data/creator_crm.db` | Local SQLite DB (WAL mode) |
| `DEMO_MODE` | `auto` | `auto`, `true`, or `false` (`auto` switches to `live` when a live key is configured) |
| `YOUTUBE_API_KEY` | *(empty)* | Live YouTube channel discovery (Google Cloud Console → Enable YouTube Data API v3 → API Key; 10k free units/day with 24h SQLite cache) |
| `TIKTOK_MS_TOKEN` | *(empty)* | Live TikTok discovery (requires `uv pip install -e ".[full]" && uv run playwright install chromium`; copy `ms_token` cookie from logged-out tiktok.com) |
| `INSTAGRAM_SESSION_USER` / `DISCOVERY_PROXY_URL` | *(empty)* | Optional Instaloader session & residential proxy for throttled public metadata |
| `REACHER_URL` / `REACHER_API_KEY` | *(empty)* | Self-hosted `reacherhq/check-if-email-exists` SMTP verification (falls back to built-in syntax + disposable + MX check) |
| `OLLAMA_HOST` / `OLLAMA_MODEL` | *(empty)* / `llama3.2` | Local Ollama LLM niche & brand-safety scoring (falls back to deterministic rules) |
| `KRAYIN_URL` / `KRAYIN_TOKEN` / `KRAYIN_WEBHOOK_SECRET` | *(empty)* | Two-way Krayin CRM lead push & webhook stage sync |
| `POSTAL_URL` / `POSTAL_API_KEY` | *(empty)* | Live outreach delivery via self-hosted Postal mail server (defaults to safe Dry-Run Outbox; **never** send cold email from your primary store domain) |
| `SENDER_NAME` / `SENDER_EMAIL` / `SENDER_PHYSICAL_ADDRESS` | Demo placeholders | **Required by CAN-SPAM** before live sends; use a warmed secondary outreach domain |
| `DEFAULT_DAILY_MAILBOX_CAP` | `40` | Daily mailbox send cap (`1–500`) |
| `DEFAULT_SEND_WINDOW_START` / `DEFAULT_SEND_WINDOW_END` | `09:00` / `17:00` | Daily UTC send window (`HH:MM`) |
| `DEFAULT_BRAND_PRODUCT` | Demo placeholder | Default `{product}` merge variable |

---

## 4. Operator Workflows for AI Agents

1. **Discover & Qualify Niche Creators:** Call `POST /api/discover` with the founder's platform, keywords, and follower range, then query `GET /api/creators?min_score=75&email_status=safe&sort_by=score` to shortlist top-fit creators.
2. **Verify Contacts & Rescore Shortlist:** For any newly imported creators (`POST /api/creators`), run `POST /api/creators/{id}/extract-contacts`, `POST /api/creators/{id}/verify-email`, and `POST /api/creators/{id}/rescore` before outreach.
3. **Launch a Safe Dry-Run Seeding Sequence:** Create a 3-step sequence via `POST /api/sequences`, preview step 1 with `POST /api/sequences/{id}/preview` to verify merge tags and CAN-SPAM footer, enroll shortlisted IDs via `POST /api/sequences/{id}/enroll`, and inspect `GET /api/outbox`.
4. **Process Replies & Queue Seeding Shipments:** Move agreed creators to `agreed` via `PATCH /api/creators/{id}`, create a manual-approval seeding draft via `POST /api/creators/{id}/seeding`, and approve/mark shipped via `PATCH /api/seeding/{request_id}`.
5. **Weekly Seeding ROI & Export Report:** Fetch `GET /api/stats` for funnel conversion and attributed revenue, and export the full filtered creator roster via `GET /api/creators?format=csv`.
6. **Honor a Creator Deletion (GDPR) Request:** Locate the creator via `GET /api/creators?search=<email_or_handle>` and purge all records with `DELETE /api/creators/{id}`.

---

## 5. Troubleshooting

- **Port 8106 already in use:** Stop the existing process (`lsof -i :8106`) or set `PORT=8116` in `.env` and re-run `./start.sh`.
- **Missing `uv` or `node`:**
  - `uv`: `curl -LsSf https://astral.sh/uv/install.sh | sh`
  - `node`: Install Node.js 20+ from `https://nodejs.org`
- **TikTok discovery requires Playwright:** Run `uv pip install -e ".[full]" && uv run playwright install chromium`.
- **Reset local database / demo data:** Call `POST /api/demo/reset` or delete `data/creator_crm.db` and run `uv run python -m app.seed`.
