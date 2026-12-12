## 6. Free Creator Discovery + Contact Finder + Seeding Outreach CRM

**Replaces:** Modash, GRIN, Aspire, Upfluence (discovery + outreach) · **Savings:** $300–$2,500/mo · **Difficulty:** 2+ Weeks · **Hosting:** $15–40/mo

### What it replaces & why it's worth building
Creator platforms charge mostly for a searchable creator database and an outreach inbox. For a brand that only needs a few hundred niche creators a month, a self-built crawler + CRM covers most of it.

### Verified repos to wire together
| Repo | Stars | Last push | License | Role in this tool |
|---|---|---|---|---|
| [googleapis/google-api-python-client](https://github.com/googleapis/google-api-python-client) | ★8,997 | 2026-12-10 | Free for business (`Apache-2.0`) | Official YouTube Data API client: search channels by keyword, pull subscriber/view stats and the About-page description. |
| [davidteather/TikTok-Api](https://github.com/davidteather/TikTok-Api) | ★6,789 | 2026-11-28 | Free for business (`MIT`) | Unofficial TikTok wrapper: hashtag/keyword → creator profiles, follower counts, recent video stats. |
| [instaloader/instaloader](https://github.com/instaloader/instaloader) | ★14,100 | 2026-12-01 | Free for business (`MIT`) | Instagram public profile + post metadata (bio, followers, recent engagement). |
| [reacherhq/check-if-email-exists](https://github.com/reacherhq/check-if-email-exists) | ★10,613 | 2026-11-26 | Free for business (`MIT`) | Verifies a found email address exists before sending (protects sender reputation). |
| [krayin/laravel-crm](https://github.com/krayin/laravel-crm) | ★24,338 | 2026-12-11 | Free for business (`MIT`) | Open-source CRM for the creator pipeline (stages: found → contacted → replied → seeded → posted). |
| [postalserver/postal](https://github.com/postalserver/postal) | ★17,025 | 2026-12-07 | Free for business (`MIT`) | Self-hosted mail server to send the outreach sequences and track opens/bounces. |

### Architecture & data flow
1. Seed inputs: niche keywords/hashtags and competitor brand handles (e.g. creators tagging competitor jewelry brands).
2. Discovery workers per platform → `creators` table (platform, handle, followers, avg views of last 10 posts, engagement rate, bio, links, country guess).
3. Contact extraction: regex for emails in bio/About/link-in-bio pages → candidate emails → check-if-email-exists → `email_status`.
4. Scoring: engagement rate, view/follower ratio, niche keyword match in captions (LLM), brand-safety flags → `score`.
5. Qualified creators pushed into Krayin CRM as leads via its API with tags.
6. Outreach sequence (3 steps) sent through Postal with personalization (recent video title); replies land in a shared inbox and update the lead stage.
7. Seeding: when stage = `agreed`, create a draft Shopify order or send product via the brand's normal fulfillment (manual approval).

### Glue code the build agent needs to write
- `POST /api/discover {platform, keywords[], min_followers, max_followers}` → job.
- Platform workers `discover_youtube.py`, `discover_tiktok.py`, `discover_instagram.py` with per-platform rate limiters + caching.
- `extract_contacts(creator)` — bio regex, link-in-bio page fetch, email verification call.
- `score_creator(creator)` — formula + LLM niche/brand-safety classifier.
- `sync_to_crm()` — Krayin lead create/update; webhook back on stage change.
- Sequence engine: templates with `{first_name}`, `{recent_video}`; send window, daily cap per mailbox, auto-stop on reply.
- UI: CreatorSearch table, CreatorProfile drawer, Sequence builder.

### Hosting & ongoing cost
- Railway web + workers + Postgres ≈ $10–25/mo; Krayin needs PHP + MySQL (another ≈ $5–10/mo).
- Postal needs a server with port 25 open (many clouds block it) — a small VPS ≈ $5–10/mo, or swap Postal for a transactional provider.
- Residential proxies for TikTok/IG discovery: pay per GB.

### Honest gotchas & hard limits
- Instagram and TikTok actively block scraping; instaloader without login is heavily rate-limited, and logging in risks the account. Keep volumes small or use official APIs where you qualify.
- YouTube Data API has a daily quota (search calls are expensive) — cache results.
- Cold email must follow CAN-SPAM/GDPR: real sender identity, physical address, one-click unsubscribe; warm up new domains and never send from the main brand domain.
- Creator emails are personal data — store minimally and delete on request.
- Paid platforms win on audience demographics (age/country of followers) and fake-follower detection.

---

