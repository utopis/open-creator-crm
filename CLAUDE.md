# Open Creator CRM — Agent Instructions

This repository ships with a full operator skill in **`SKILL.md`**. Always read `SKILL.md` before running commands or calling the API.

## Quick Start for Coding Agents (Claude Code / Cursor / Antigravity)

1. **Read `SKILL.md`** for exact REST endpoints, `.env` keys, CAN-SPAM guardrails, and operator workflows.
2. **Boot the app** with `./start.sh` (defaults to `http://localhost:8106`).
3. **Verify health** via `curl -s http://localhost:8106/api/health` and confirm `"status": "ok"`.
4. **Automate via the local API** (`POST /api/discover`, `GET /api/creators`, `POST /api/sequences`, `POST /api/sequences/{id}/enroll`, `POST /api/creators/{id}/seeding`, `POST /api/settings`) instead of editing SQLite directly.
5. **Compliance first:** Never configure live Postal sending without a real `SENDER_NAME`, warmed secondary `SENDER_EMAIL`, and valid `SENDER_PHYSICAL_ADDRESS`. Never hardcode secrets in tracked files.
