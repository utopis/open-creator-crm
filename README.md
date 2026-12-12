# Open Creator CRM — Free Self-Hosted Creator Discovery & Seeding CRM

Stop paying **$300–$2,500/mo** for Modash, GRIN, Aspire, or Upfluence just to find niche creators, verify their emails, and manage a product-seeding pipeline.

**Open Creator CRM** is a free, open-source, obsidian dark-mode (with light-mode toggle) creator discovery engine, contact verifier, fit scorer, Kanban CRM, and 3-step seeding outreach tool built by the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)**. Run it locally on your Mac or Linux machine for **$0/mo** — it boots immediately with a clearly labeled **fictional demo dataset** (250 sample creators for a fictional jewelry & clean-beauty brand, Solmere Studio) so you can explore every workflow right away, then plug in your own API keys whenever you are ready to run live.

---

## What It Does
- **Multi-Platform Creator Discovery:** Built-in adapters for YouTube (`google-api-python-client` with quota-saving SQLite cache), TikTok (`TikTokApi` optional `full` extra), and Instagram (`instaloader` public profile metadata with conservative rate limiting), plus manual creator entry.
- **Contact Extraction & Email Verification:** Extracts candidate emails and link-in-bio URLs from bios and descriptions, then verifies deliverability via self-hosted **Reacher** (`check-if-email-exists`) or the built-in RFC syntax + disposable-domain + `dnspython` MX fallback (`safe`, `risky`, `invalid`, `unknown`).
- **Transparent Creator Fit Scoring (0–100):** Scores every creator across Engagement Rate, Avg Views / Followers ratio (last 10 posts), niche keyword match, and brand-safety flags — with an optional local **Ollama** LLM classifier and deterministic rule-based fallback.
- **Built-in Kanban Pipeline + Krayin CRM Sync:** Drag-and-drop pipeline (`Found` → `Contacted` → `Replied` → `Agreed` → `Seeded` → `Posted`) with a manual-approval seeding draft queue (never fires unsolicited Shopify orders), plus two-way **Krayin CRM** REST sync and webhook (`POST /api/webhooks/krayin`).
- **CAN-SPAM Compliant 3-Step Sequences + Safe Dry-Run Outbox:** Template builder with `{first_name}`, `{handle}`, `{recent_video}`, and `{product}` variables, send window, daily mailbox cap, auto-stop on reply, mandatory CAN-SPAM footer + one-click `/api/unsubscribe/:token`, and **Postal** mail server delivery (defaults to local Dry-Run Outbox — zero external emails are sent until live keys are configured).
- **Analytics, CSV Exports & GDPR Purge:** Pipeline KPIs, Recharts funnel and cohort charts, CSV export on every table, and 1-click GDPR delete-on-request (`DELETE /api/creators/:id`).

---

## Option 1 · 1-Prompt Setup (Claude Code / Antigravity / Cursor) — Fastest

Paste this single sentence into Claude Code, Antigravity, or Cursor:

> *"Clone `https://github.com/utopis/open-creator-crm`, run `./start.sh`, and give me the local URL so I can open Open Creator CRM on port 8106 and start building my creator seeding pipeline."*

> **Built-in AI Agent Skill:** This repo includes [`SKILL.md`](SKILL.md) and [`CLAUDE.md`](CLAUDE.md) so Claude Code, Antigravity, and Cursor can automatically boot the server, configure keys, discover & verify creators, enroll outreach sequences, and manage seeding drafts via the local REST API.

---

## Option 2 · 1-Command Terminal Setup (Mac / Linux)

Requires [`uv`](https://docs.astral.sh/uv/) and Node.js 20+ (no Docker required):

```bash
git clone https://github.com/utopis/open-creator-crm.git && cd open-creator-crm && ./start.sh
```

Then open **`http://localhost:8106`** in your browser. On first boot with no API keys set, the app loads **DEMO DATA** (250 fictional creators, 2 sample sequences, dry-run outbox history, and sample seeding drafts).

Reset the demo dataset anytime with:
```bash
uv run python -m app.seed
```

---

## Option 3 · Docker Setup

Run with Docker Compose (works out of the box on port `8106`):

```bash
git clone https://github.com/utopis/open-creator-crm.git && cd open-creator-crm
docker compose up --build
```

Or launch via the helper script:
```bash
USE_DOCKER=1 ./start.sh
```

Then open **`http://localhost:8106`**. Data persists in `./data` mounted to `/app/data`.

---

## Configuration & Environment Variables

All integrations are optional and configured via `.env` (or saved safely from the **Settings & Connect** page in the UI, which masks secrets on read). Leave keys blank to stay in safe demo / fallback mode.

| Variable | Service / Purpose | Default / Fallback |
|---|---|---|
| `PORT` | HTTP server port | `8106` |
| `HOST` | Bind address | `0.0.0.0` |
| `APP_BASE_URL` | Base URL used in unsubscribe links | `http://localhost:8106` |
| `DATABASE_URL` | SQLite path (or Postgres URI for scaling) | `sqlite:///./data/creator_crm.db` |
| `DEMO_MODE` | `auto`, `true`, or `false` | `auto` (demo until a live key is set) |
| `YOUTUBE_API_KEY` | YouTube Data API v3 (`google-api-python-client`) | Cached demo discovery |
| `TIKTOK_MS_TOKEN` | TikTok `ms_token` cookie (`TikTokApi` optional `full` extra) | Demo discovery fallback |
| `INSTAGRAM_SESSION_USER` | Optional Instaloader session user (blank = anonymous public metadata) | Anonymous / demo fallback |
| `DISCOVERY_PROXY_URL` | Optional residential proxy URL for TikTok / Instagram | Direct connection |
| `REACHER_URL` / `REACHER_API_KEY` | Self-hosted Reacher email verifier HTTP endpoint | Built-in syntax + disposable + `dnspython` MX check |
| `OLLAMA_HOST` / `OLLAMA_MODEL` | Optional local Ollama LLM for niche & brand-safety scoring | Deterministic rule-based scorer |
| `KRAYIN_URL` / `KRAYIN_TOKEN` / `KRAYIN_WEBHOOK_SECRET` | Krayin CRM lead push & `X-Krayin-Signature` webhook check | Built-in local Kanban pipeline |
| `POSTAL_URL` / `POSTAL_API_KEY` | Self-hosted Postal mail server HTTP API | Local Dry-Run Outbox (zero external emails) |
| `SENDER_NAME` / `SENDER_EMAIL` / `SENDER_PHYSICAL_ADDRESS` | CAN-SPAM sender identity & physical mailing address | Demo placeholder values (replace before live sends) |
| `DEFAULT_DAILY_MAILBOX_CAP` | Daily outreach send cap per mailbox (`1–500`) | `40` |
| `DEFAULT_SEND_WINDOW_START` / `DEFAULT_SEND_WINDOW_END` | Daily send window in `HH:MM` 24-hour UTC format | `09:00` / `17:00` |
| `DEFAULT_BRAND_PRODUCT` | Default `{product}` merge variable for sequences | Demo product placeholder |

To install the optional TikTok Playwright extra:
```bash
uv pip install -e ".[full]" && uv run playwright install chromium
```

---

## Honest Limitations & Compliance

- **Demo data is fictional:** Out of the box, Open Creator CRM seeds 250 fictional creator profiles ("Solmere Studio") with RFC 2606 `example.*` addresses so you can test the full workflow safely. Demo metrics and revenue numbers are synthetic and clearly badged as **DEMO DATA**.
- **Instagram and TikTok actively block scraping:** `instaloader` without login is heavily rate-limited, and logging in with a primary account risks suspension. Keep discovery volumes low, use residential proxies where appropriate, or use official platform APIs when eligible.
- **YouTube Data API quota:** `search.list` consumes 100 units out of the 10,000 free units/day quota. Built-in 24-hour SQLite caching helps conserve quota, but broad repeated queries will still hit daily limits.
- **Cold email compliance (CAN-SPAM / GDPR):** Before sending live email through Postal, set a real sender identity, valid physical mailing address, and warmed secondary outreach domain — never send cold outreach from your primary brand or store domain.
- **Personal data handling:** Creator emails are personal data. Store only what you need and honor removal requests immediately via the **Delete Data** button (`DELETE /api/creators/:id`).
- **Audience demographics & fake-follower audits:** Paid enterprise platforms still have an edge on verified follower age/location demographics and deep bot-follower detection.
- **Self-hosting mail & external CRM:** Running your own Postal server requires a VPS with outbound port 25 open (blocked by many cloud providers), and running external Krayin CRM requires PHP + MySQL (though the built-in Kanban works standalone).

---

## Want to Turn Your Creator Pipeline Into High-Converting AI Ads?

Finding and seeding creators should be free. Scaling winning angles, UGC variations, and creative workflows with AI is what we build inside the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)**:
- **Shared AI ad & creative workflows** designed to plug straight into Claude Code, Antigravity, or Cursor
- **Agentic editing & AI creative production playbooks** for e-commerce teams
- **Open-source e-commerce tooling & operator teardowns** shared directly by founders and growth operators

👉 **[Check out the AI Commerce Community →](https://ai-commerce-community.up.railway.app)**

---

---

## Unlock All 13+ Free E-Commerce Repos & Private AI Agent Skills

This tool is just **1 of 13+ open-source e-commerce SaaS replacements** built by the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)** — covering Creative Analytics, 1st-Party Attribution, Store & Meta Ad Spy, GEO/SEO AI Search, AI Ad Ripper, Creator CRM, Landing Page Builder, MMM Budget Planner, Server-Side Tracking, AI Helpdesk, LTV Cohorts, AI Shopping Agent, and SMS Commerce.

Inside the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)** you get:
- **Every free & member-only e-commerce repo** in one place (with `SKILL.md` agent setups for Claude Code, Antigravity & Cursor)
- **Private agentic ad-creation, AI B-roll, and one-shot creative workflows**
- **50%+ off frontier AI models** and 40+ 8- and 9-figure operators sharing what is working right now

👉 **[Join the AI Commerce Community for all our other repos →](https://ai-commerce-community.up.railway.app)**


## License & Attribution

MIT License — see [LICENSE](LICENSE).

Built with and integrated against these upstream open-source projects:
- [`googleapis/google-api-python-client`](https://github.com/googleapis/google-api-python-client) (`Apache-2.0`)
- [`davidteather/TikTok-Api`](https://github.com/davidteather/TikTok-Api) (`MIT`)
- [`instaloader/instaloader`](https://github.com/instaloader/instaloader) (`MIT`)
- [`reacherhq/check-if-email-exists`](https://github.com/reacherhq/check-if-email-exists) (`MIT`)
- [`ollama/ollama`](https://github.com/ollama/ollama) (`MIT`)
- [`krayin/laravel-crm`](https://github.com/krayin/laravel-crm) (`MIT`)
- [`postalserver/postal`](https://github.com/postalserver/postal) (`MIT`)
