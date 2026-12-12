# QA Changelog — Open Creator CRM

Comprehensive adversarial QA audit, bug-fix, input-validation, and UI polish pass for the standalone `utopis/open-creator-crm` repository.

---

## Backend Bugs & Holes Fixed

1. **`POST /api/settings` could brick the entire application (`app/config.py`, `app/main.py`)**
   - **Hole:** Saving a non-integer `DEFAULT_DAILY_MAILBOX_CAP` (e.g. `"abc"` or `""`) wrote the invalid value into `.env` and `os.environ`, causing `int(os.getenv(...))` inside `get_settings()` to raise `ValueError` (HTTP 500) on every subsequent request.
   - **Fix:** Added `validate_env_updates()` in `app/config.py` (validates integer cap `1–500`, `HH:MM` 24-hour send window times, URL schemes for service URLs, and email format for `SENDER_EMAIL`) and enforced HTTP `422` in `POST /api/settings`. Hardened `get_settings()` with `_safe_int_env()` so malformed env values safely fall back to defaults.

2. **`PATCH` endpoints crashed with HTTP 500 (`sqlite3.IntegrityError`) on `null` fields (`app/main.py`)**
   - **Hole:** Sending `{"stage": null}` / `{"notes": null}` to `PATCH /api/creators/{id}`, `{"status": null}` to `PATCH /api/seeding/{id}`, or `{"name": null}` / `{"steps": []}` to `PATCH /api/sequences/{id}` passed `None` directly into `NOT NULL` SQLite columns or persisted empty step arrays.
   - **Fix:** Explicitly rejected `null` values on non-nullable fields and empty `steps` arrays with HTTP `422`.

3. **`POST /api/creators` crashed with HTTP 500 on whitespace names and allowed empty handles (`app/models.py`, `app/main.py`)**
   - **Hole:** `display_name: "   "` passed `min_length=1` and crashed `display_name.split()[0]` with `IndexError`; `handle: "@@@"` stripped to `""`; malformed emails were silently accepted; upserting an existing `(platform, handle)` dropped updated `email`, `display_name`, and `niche`.
   - **Fix:** Added Pydantic field validators stripping and validating `handle`, `display_name`, `niche`, `country_guess`, and `email` (returning `422` on invalid input), and updated `_upsert_discovered_creator()` to safely derive `first_name`/`avatar_seed` and persist updated fields on upsert.

4. **`PATCH /api/creators/{id}` left stale `email_verification_json` when email changed (`app/main.py`)**
   - **Hole:** Changing a creator's email reset `email_status` to `"unknown"` but left the old email's verification payload intact.
   - **Fix:** Reset `email_verification_json` to `"{}"` whenever `email` is modified.

5. **Sequence templates crashed with HTTP 500 on stray braces & invalid send windows (`app/adapters/postal_outreach.py`, `app/models.py`)**
   - **Hole:** `render_template_step()` used Python `str.format_map()`, throwing `ValueError` (HTTP 500) whenever a user typed `{unclosed`, `{}`, or `{0}`. `compute_scheduled_timestamp()` parsed `"25:99"` without range checking and threw `ValueError` inside `datetime.replace()`.
   - **Fix:** Replaced `format_map()` with regex-based `_safe_render()` that substitutes only valid `{var}` tokens and never crashes on stray braces. Added `HH:MM` validation on `SequenceCreate`/`SequenceUpdate` and bounds checking in `compute_scheduled_timestamp()`.

6. **`POST /api/sequences/{id}/preview` masked missing creators and crashed on empty steps (`app/main.py`)**
   - **Hole:** Passing a nonexistent `creator_id` silently fell back to a hardcoded fake persona instead of returning `404`; empty `steps` crashed with `IndexError`; calling without a JSON body failed with `422`.
   - **Fix:** Return `404` when an explicit `creator_id` is not found, `400` if a sequence has no steps, and default `payload` via `Body(default_factory=...)`. Also aligned `SequencePreviewRequest.step_number` upper bound (`1–10`) with `SequenceStep.step`.

7. **`GET/POST /api/unsubscribe/{token}` unescaped HTML (XSS) (`app/main.py`)**
   - **Hole:** Rendered `row['email'] or row['handle']` raw into an `HTMLResponse`.
   - **Fix:** Escaped identity text via `html.escape()` and updated page title to `Open Creator CRM`.

8. **`POST /api/discover` accepted `min_followers > max_followers` and unhandled upstream errors (`app/models.py`, `app/main.py`)**
   - **Hole:** Inverted follower bounds were silently ignored; upstream live discovery / Krayin / Postal `httpx` errors bubbled up as raw `500` tracebacks.
   - **Fix:** Added Pydantic `@model_validator` rejecting `min_followers > max_followers` with `422` and caught upstream errors to return `502` with clear messages.

9. **Query/webhook edge cases (`app/main.py`)**
   - **Hole:** Export endpoints accepted arbitrary `format` values; `GET /api/creators` accepted negative `min_followers`/`min_score`; `POST /api/webhooks/krayin` with no identifier returned a generic `404`; `POST /api/outbox/{id}/simulate-reply` failed if called with no body.
   - **Fix:** Constrained `format` to `Literal["json", "csv"]`, added `ge=0` query bounds, returned `400` when Krayin webhook omits all identifiers, and defaulted `OutboxReplyRequest` via `Body(default_factory=...)`.

---

## Frontend Bugs, Holes & UI Polish Fixed

1. **Broken Tailwind grid class in Discovery Runner (`web/src/views/CreatorsView.tsx`)**
   - **Hole:** Used nonexistent `md:col-span-1.5` classes on the Min/Max Followers inputs, breaking the 12-column grid alignment.
   - **Fix:** Replaced with valid `md:col-span-2` / `md:col-span-4` 12-column layout responsive down to `375px`.

2. **Missing pagination, Add Creator modal, and filter reset (`web/src/views/CreatorsView.tsx`)**
   - **Hole:** Only the first 100 of 250 creators were ever reachable (no Prev/Next pagination), `POST /api/creators` was unexposed in the UI, and bulk-selected IDs persisted across filter changes.
   - **Fix:** Added 50/page pagination controls, an **Add Creator** modal wired to `POST /api/creators`, a **Clear** filters button, automatic selection reset on filter changes, and client-side validation for `min_followers <= max_followers`.

3. **Creator Profile Drawer gaps (`web/src/components/CreatorDrawer.tsx`, `web/src/api.ts`)**
   - **Hole:** Backend `POST /api/creators/{id}/extract-contacts` was not exposed; only `stage` was editable (no UI for email, notes, discount code, or attribution metrics); `detail.outbox` and `detail.seeding_requests` returned by the API were ignored; no error state or Escape key handler.
   - **Fix:** Added **Extract Contacts** action button, inline **Edit** form for email/notes/discount code/attribution, Seeding Requests & Outbox Messages summary panels, Escape-to-close, empty state for timeline, error/retry UI, and red error toast styling.

4. **Light-mode & responsive fixes (`web/index.html`, `web/src/App.tsx`, `web/src/views/OverviewView.tsx`, all views)**
   - **Hole:** `<body>` hardcoded dark background `#09090b` even in light mode; theme flashed before React hydration; `<select>`/`<input>` elements lacked explicit light-mode text classes; Recharts tooltips & gridlines hardcoded dark colors; mobile header hid brand identity; `SettingsView` webhook URL could overflow 375px viewports.
   - **Fix:** Added pre-paint theme script in `index.html`, theme-aware `<body>` classes, persisted `occ_theme` in `localStorage` (with `fcc_theme` fallback), light/dark Recharts styling, responsive mobile header, `break-all` on webhook URL, and verified readable contrast in both Obsidian Dark and Clean Light modes.

5. **Missing loading, error, and empty states & broken CSV filters (`OverviewView`, `PipelineView`, `SequencesView`, `OutboxView`, `SettingsView`)**
   - **Holes:** Unhandled promise rejections on fetch failures (leaving views stuck on loading text); missing empty states on Overview tables/charts, Kanban columns, Seeding table, Sequences list, and Outbox table; Pipeline CSV export dropped `platformFilter`; Outbox CSV export dropped `search` and omitted `queued_cap_reached` status; Sequences preview buttons hardcoded `[1, 2, 3]` instead of using `draft.steps`; literal backticks rendered in the Product label; accidental 1-click Reset Demo Data and Delete Sequence had no confirmation; error toasts rendered with green success styling; `api.ts` showed raw JSON instead of parsed FastAPI `detail` messages.
   - **Fix:** Patched every view with loading, error (+ Retry), and empty states; fixed CSV export URLs; added confirmation prompts for destructive actions; fixed dynamic preview step tabs and JSX label; distinguished success vs error toasts; parsed FastAPI validation errors cleanly in `api.ts`; labeled demo mode clearly in `OverviewView`.

---

## Packaging, `start.sh`, Tests & Documentation

- **`pyproject.toml`:** Renamed package to `open-creator-crm` and added `[dependency-groups] dev` so plain `uv run pytest -q` works out of the box from a fresh clone.
- **`start.sh`:** Added pre-flight port availability check (`check_port_available`) that fails with exit code `1` and a clear error message if port `8106` (or configured `PORT`) is already in use; updated all copy to Open Creator CRM.
- **`docker-compose.yml`:** Made `.env` optional (`required: false`) so `docker compose up --build` works directly from a fresh clone.
- **Branding & Docs:** Rewrote `README.md` in `open-ad-spy` style pointing to `https://github.com/utopis/open-creator-crm` and `https://ai-commerce-community.up.railway.app`, replaced all legacy references across code/config/UI, and verified zero forbidden terms.

---

## Final Verification Results (Observed)

1. **`uv run pytest -q`**
   - Result: **`16 passed, 1 warning in 0.89s`** (exit code `0`).
2. **`cd web && npm install --no-audit --no-fund && npm run build`** (runs `tsc -b && vite build`)
   - Result: **`tsc -b` passed with 0 errors; Vite production bundle built in `4.01s`** (`dist/index.html`, `dist/assets/index-*.css`, `dist/assets/index-*.js`, exit code `0`).
3. **Live server (`./start.sh` on port `8106`) + `curl` end-to-end verification**
   - `./start.sh` booted cleanly from fresh clone state (created `.env` from `.env.example`, ran `uv sync`, started uvicorn on `0.0.0.0:8106`).
   - Second `./start.sh` invocation while port `8106` was in use exited with code `1` and printed: `❌ Port 8106 is already in use.`
   - Exercised all 58 API & SPA checks via `curl` (health, stats, settings + bad inputs `422`, YouTube/TikTok/Instagram discovery + bad inputs `422`, creators list/create/detail/patch/delete + bad inputs `422`/`404`, extract-contacts, verify-email, rescore, sync-crm, Krayin webhook `400`/`200`, pipeline + seeding CRUD & CSV exports, sequences CRUD/preview/enroll + bad inputs `422`/`404`, outbox + CSV + simulate-reply, CAN-SPAM unsubscribe `200`/`404`, GDPR delete + demo reset): **58/58 passed**.
   - Server stopped and port `8106` verified free (`PORT_8106_FREE`).
