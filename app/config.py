"""Configuration, environment loading, integration status, and safe .env management."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import dotenv_values, load_dotenv

_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_URL_KEYS = {"DISCOVERY_PROXY_URL", "REACHER_URL", "OLLAMA_HOST", "KRAYIN_URL", "POSTAL_URL"}
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _safe_int_env(key: str, default: int, minimum: int = 1, maximum: int = 65535) -> int:
    raw = os.getenv(key, "").strip()
    if not raw:
        return default
    try:
        val = int(raw)
        if minimum <= val <= maximum:
            return val
    except ValueError:
        pass
    return default

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

# Keys allowed to be viewed/updated through the local Settings UI.
MANAGED_ENV_KEYS: list[dict[str, Any]] = [
    {
        "key": "YOUTUBE_API_KEY",
        "group": "discovery",
        "secret": True,
        "label": "YouTube Data API v3 Key",
        "placeholder": "AIzaSy...",
        "help": "Google Cloud Console -> APIs & Services -> Enable YouTube Data API v3 -> Credentials -> API Key.",
    },
    {
        "key": "TIKTOK_MS_TOKEN",
        "group": "discovery",
        "secret": True,
        "label": "TikTok ms_token Cookie",
        "placeholder": "ms_token cookie value",
        "help": "Optional 'full' extra (uv pip install -e '.[full]'). Copy ms_token cookie from a logged-out tiktok.com session.",
    },
    {
        "key": "INSTAGRAM_SESSION_USER",
        "group": "discovery",
        "secret": False,
        "label": "Instagram Public Handle / Optional Session User",
        "placeholder": "Leave blank for anonymous public metadata",
        "help": "Instaloader runs anonymously for public profiles at strict low rate limits. Avoid logging in with a brand account.",
    },
    {
        "key": "DISCOVERY_PROXY_URL",
        "group": "discovery",
        "secret": True,
        "label": "Discovery Residential Proxy URL",
        "placeholder": "http://user:pass@proxy-host:port",
        "help": "Optional residential proxy used for TikTok/Instagram discovery to reduce IP blocks.",
    },
    {
        "key": "REACHER_URL",
        "group": "verification",
        "secret": False,
        "label": "Reacher Email Verifier URL",
        "placeholder": "http://localhost:8080",
        "help": "Self-hosted reacherhq/check-if-email-exists HTTP endpoint. Fallback uses built-in syntax + MX + disposable check.",
    },
    {
        "key": "REACHER_API_KEY",
        "group": "verification",
        "secret": True,
        "label": "Reacher API Key (Optional)",
        "placeholder": "reacher_live_...",
        "help": "Optional Authorization token if your Reacher server or Reacher Cloud requires authentication.",
    },
    {
        "key": "OLLAMA_HOST",
        "group": "scoring",
        "secret": False,
        "label": "Ollama Host URL",
        "placeholder": "http://localhost:11434",
        "help": "Optional local Ollama server for LLM niche + brand-safety scoring. Falls back to deterministic rules when blank.",
    },
    {
        "key": "OLLAMA_MODEL",
        "group": "scoring",
        "secret": False,
        "label": "Ollama Model",
        "placeholder": "llama3.2",
        "help": "Model pulled in Ollama (e.g., llama3.2, mistral, qwen2.5:7b).",
    },
    {
        "key": "KRAYIN_URL",
        "group": "crm",
        "secret": False,
        "label": "Krayin CRM Base URL",
        "placeholder": "https://crm.yourdomain.com",
        "help": "Self-hosted krayin/laravel-crm URL for pushing qualified creators as leads.",
    },
    {
        "key": "KRAYIN_TOKEN",
        "group": "crm",
        "secret": True,
        "label": "Krayin API Bearer Token",
        "placeholder": "krayin_api_token...",
        "help": "Generate an API token in Krayin CRM Settings -> Integrations -> API.",
    },
    {
        "key": "KRAYIN_WEBHOOK_SECRET",
        "group": "crm",
        "secret": True,
        "label": "Krayin Webhook Secret",
        "placeholder": "whsec_...",
        "help": "Optional shared secret verified via X-Krayin-Signature on POST /api/webhooks/krayin.",
    },
    {
        "key": "POSTAL_URL",
        "group": "outreach",
        "secret": False,
        "label": "Postal Mail Server URL",
        "placeholder": "https://postal.yourdomain.com",
        "help": "Self-hosted postalserver/postal server URL. Never send cold outreach from your main brand domain.",
    },
    {
        "key": "POSTAL_API_KEY",
        "group": "outreach",
        "secret": True,
        "label": "Postal Server API Key",
        "placeholder": "X-Server-API-Key...",
        "help": "Create a Server Credential in Postal -> Credentials -> Add Credential (API).",
    },
    {
        "key": "SENDER_NAME",
        "group": "compliance",
        "secret": False,
        "label": "CAN-SPAM Sender Identity",
        "placeholder": "Maya Chen — Solmere Studio Creator Partnerships",
        "help": "Real sender name & brand shown in every outreach email header and footer.",
    },
    {
        "key": "SENDER_EMAIL",
        "group": "compliance",
        "secret": False,
        "label": "Outreach From Email (Warmed Secondary Domain)",
        "placeholder": "partnerships@solmerestudio.example.com",
        "help": "Use a warmed secondary outreach domain, never your primary transactional/Shopify domain.",
    },
    {
        "key": "SENDER_PHYSICAL_ADDRESS",
        "group": "compliance",
        "secret": False,
        "label": "CAN-SPAM Physical Mailing Address",
        "placeholder": "548 Market St, Suite 41200, San Francisco, CA 94104",
        "help": "Required by CAN-SPAM in the footer of every commercial outreach email.",
    },
    {
        "key": "DEFAULT_DAILY_MAILBOX_CAP",
        "group": "compliance",
        "secret": False,
        "label": "Daily Mailbox Send Cap",
        "placeholder": "40",
        "help": "Maximum emails per mailbox per day to protect sender reputation.",
    },
    {
        "key": "DEFAULT_SEND_WINDOW_START",
        "group": "compliance",
        "secret": False,
        "label": "Send Window Start (HH:MM)",
        "placeholder": "09:00",
        "help": "Earliest local time to dispatch sequence steps.",
    },
    {
        "key": "DEFAULT_SEND_WINDOW_END",
        "group": "compliance",
        "secret": False,
        "label": "Send Window End (HH:MM)",
        "placeholder": "17:00",
        "help": "Latest local time to dispatch sequence steps.",
    },
    {
        "key": "DEFAULT_BRAND_PRODUCT",
        "group": "compliance",
        "secret": False,
        "label": "Default Seeding Product",
        "placeholder": "Solmere 18k Waterproof Rope Chain & Pearl Hoop Set",
        "help": "Used as the default {product} merge variable in outreach sequences.",
    },
]

SECRET_KEYS = {item["key"] for item in MANAGED_ENV_KEYS if item["secret"]}
ALLOWED_KEYS = {item["key"] for item in MANAGED_ENV_KEYS}


@dataclass
class Settings:
    port: int
    host: str
    app_base_url: str
    database_url: str
    demo_mode_setting: str
    youtube_api_key: str
    tiktok_ms_token: str
    instagram_session_user: str
    instagram_session_file: str
    discovery_proxy_url: str
    reacher_url: str
    reacher_api_key: str
    ollama_host: str
    ollama_model: str
    krayin_url: str
    krayin_token: str
    krayin_webhook_secret: str
    postal_url: str
    postal_api_key: str
    sender_name: str
    sender_email: str
    sender_physical_address: str
    default_daily_mailbox_cap: int
    default_send_window_start: str
    default_send_window_end: str
    default_brand_product: str

    @property
    def has_any_live_key(self) -> bool:
        return bool(
            self.youtube_api_key
            or self.tiktok_ms_token
            or (self.reacher_url)
            or (self.krayin_url and self.krayin_token)
            or (self.postal_url and self.postal_api_key)
        )

    @property
    def mode(self) -> str:
        flag = (self.demo_mode_setting or "auto").strip().lower()
        if flag in ("true", "1", "yes", "demo"):
            return "demo"
        if flag in ("false", "0", "no", "live"):
            return "live"
        return "live" if self.has_any_live_key else "demo"

    @property
    def is_demo(self) -> bool:
        return self.mode == "demo"

    @property
    def sqlite_path(self) -> Path:
        raw = self.database_url
        if raw.startswith("sqlite:///"):
            rel = raw[len("sqlite:///") :]
            p = Path(rel)
            if not p.is_absolute():
                p = BASE_DIR / p
            return p
        return BASE_DIR / "data" / "creator_crm.db"


def _reload_dotenv() -> None:
    if ENV_PATH.exists():
        load_dotenv(ENV_PATH, override=False)


def get_settings() -> Settings:
    _reload_dotenv()
    port = _safe_int_env("PORT", 8106, minimum=1, maximum=65535)
    return Settings(
        port=port,
        host=os.getenv("HOST", "0.0.0.0"),
        app_base_url=os.getenv("APP_BASE_URL", f"http://localhost:{port}"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///./data/creator_crm.db"),
        demo_mode_setting=os.getenv("DEMO_MODE", "auto"),
        youtube_api_key=os.getenv("YOUTUBE_API_KEY", "").strip(),
        tiktok_ms_token=os.getenv("TIKTOK_MS_TOKEN", "").strip(),
        instagram_session_user=os.getenv("INSTAGRAM_SESSION_USER", "").strip(),
        instagram_session_file=os.getenv("INSTAGRAM_SESSION_FILE", "").strip(),
        discovery_proxy_url=os.getenv("DISCOVERY_PROXY_URL", "").strip(),
        reacher_url=os.getenv("REACHER_URL", "").strip().rstrip("/"),
        reacher_api_key=os.getenv("REACHER_API_KEY", "").strip(),
        ollama_host=os.getenv("OLLAMA_HOST", "").strip().rstrip("/"),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.2").strip() or "llama3.2",
        krayin_url=os.getenv("KRAYIN_URL", "").strip().rstrip("/"),
        krayin_token=os.getenv("KRAYIN_TOKEN", "").strip(),
        krayin_webhook_secret=os.getenv("KRAYIN_WEBHOOK_SECRET", "").strip(),
        postal_url=os.getenv("POSTAL_URL", "").strip().rstrip("/"),
        postal_api_key=os.getenv("POSTAL_API_KEY", "").strip(),
        sender_name=os.getenv(
            "SENDER_NAME", "Maya Chen — Solmere Studio Creator Partnerships"
        ).strip(),
        sender_email=os.getenv(
            "SENDER_EMAIL", "partnerships@solmerestudio.example.com"
        ).strip(),
        sender_physical_address=os.getenv(
            "SENDER_PHYSICAL_ADDRESS",
            "548 Market St, Suite 41200, San Francisco, CA 94104",
        ).strip(),
        default_daily_mailbox_cap=_safe_int_env("DEFAULT_DAILY_MAILBOX_CAP", 40, minimum=1, maximum=500),
        default_send_window_start=os.getenv("DEFAULT_SEND_WINDOW_START", "09:00").strip(),
        default_send_window_end=os.getenv("DEFAULT_SEND_WINDOW_END", "17:00").strip(),
        default_brand_product=os.getenv(
            "DEFAULT_BRAND_PRODUCT", "Solmere 18k Waterproof Rope Chain & Pearl Hoop Set"
        ).strip(),
    )


def mask_value(value: str, secret: bool) -> str:
    if not value:
        return ""
    if not secret:
        return value
    if len(value) <= 6:
        return "•" * len(value)
    return f"{value[:3]}{'•' * min(12, len(value) - 6)}{value[-3:]}"


def get_integrations_status(settings: Settings | None = None) -> list[dict[str, Any]]:
    s = settings or get_settings()

    tiktok_installed = False
    try:
        import importlib.util

        tiktok_installed = importlib.util.find_spec("TikTokApi") is not None
    except Exception:
        tiktok_installed = False

    instaloader_installed = False
    try:
        import importlib.util

        instaloader_installed = importlib.util.find_spec("instaloader") is not None
    except Exception:
        instaloader_installed = False

    youtube_installed = False
    try:
        import importlib.util

        youtube_installed = importlib.util.find_spec("googleapiclient") is not None
    except Exception:
        youtube_installed = False

    return [
        {
            "id": "youtube",
            "name": "YouTube Data API v3",
            "repo": "googleapis/google-api-python-client",
            "license": "Apache-2.0 — free for business",
            "category": "Discovery",
            "configured": bool(s.youtube_api_key),
            "package_installed": youtube_installed,
            "mode": "live" if (s.youtube_api_key and youtube_installed) else "demo_fallback",
            "env_keys": ["YOUTUBE_API_KEY"],
            "notes": "Quota-aware channel search + statistics cache (10k free units/day).",
        },
        {
            "id": "tiktok",
            "name": "TikTok Discovery (TikTokApi)",
            "repo": "davidteather/TikTok-Api",
            "license": "MIT — free for business",
            "category": "Discovery",
            "configured": bool(s.tiktok_ms_token),
            "package_installed": tiktok_installed,
            "mode": "live" if (s.tiktok_ms_token and tiktok_installed) else "demo_fallback",
            "env_keys": ["TIKTOK_MS_TOKEN", "DISCOVERY_PROXY_URL"],
            "notes": "Optional 'full' extra (uv pip install -e '.[full]'). Requires ms_token cookie; keep volume low.",
        },
        {
            "id": "instagram",
            "name": "Instagram Public Metadata (Instaloader)",
            "repo": "instaloader/instaloader",
            "license": "MIT — free for business",
            "category": "Discovery",
            "configured": instaloader_installed,
            "package_installed": instaloader_installed,
            "mode": "live_anonymous" if (instaloader_installed and not s.is_demo) else "demo_fallback",
            "env_keys": ["INSTAGRAM_SESSION_USER", "DISCOVERY_PROXY_URL"],
            "notes": "Public profile metadata only with strict rate limiter; anonymous access is heavily throttled.",
        },
        {
            "id": "reacher",
            "name": "Reacher Email Verifier",
            "repo": "reacherhq/check-if-email-exists",
            "license": "MIT — free for business",
            "category": "Verification",
            "configured": bool(s.reacher_url),
            "package_installed": True,
            "mode": "live" if s.reacher_url else "mx_fallback",
            "env_keys": ["REACHER_URL", "REACHER_API_KEY"],
            "notes": "SMTP/mailbox verification via Reacher HTTP API, or built-in syntax + MX + disposable fallback.",
        },
        {
            "id": "ollama",
            "name": "Ollama Brand-Safety & Niche LLM",
            "repo": "ollama/ollama",
            "license": "MIT — free for business",
            "category": "Scoring",
            "configured": bool(s.ollama_host),
            "package_installed": True,
            "mode": "live" if s.ollama_host else "rule_fallback",
            "env_keys": ["OLLAMA_HOST", "OLLAMA_MODEL"],
            "notes": "Optional local LLM classifier for niche fit and brand safety; deterministic rules when unset.",
        },
        {
            "id": "krayin",
            "name": "Krayin Open-Source CRM",
            "repo": "krayin/laravel-crm",
            "license": "MIT — free for business",
            "category": "CRM",
            "configured": bool(s.krayin_url and s.krayin_token),
            "package_installed": True,
            "mode": "live" if (s.krayin_url and s.krayin_token) else "local_pipeline",
            "env_keys": ["KRAYIN_URL", "KRAYIN_TOKEN", "KRAYIN_WEBHOOK_SECRET"],
            "notes": "Two-way lead push & webhook stage sync (POST /api/webhooks/krayin). Built-in Kanban works standalone.",
        },
        {
            "id": "postal",
            "name": "Postal Self-Hosted Mail Server",
            "repo": "postalserver/postal",
            "license": "MIT — free for business",
            "category": "Outreach",
            "configured": bool(s.postal_url and s.postal_api_key),
            "package_installed": True,
            "mode": "live" if (s.postal_url and s.postal_api_key and not s.is_demo) else "dry_run_outbox",
            "env_keys": ["POSTAL_URL", "POSTAL_API_KEY"],
            "notes": "Sends sequences via Postal HTTP API when configured; otherwise writes to local Dry-Run Outbox.",
        },
    ]


def get_masked_env_entries() -> list[dict[str, Any]]:
    _reload_dotenv()
    file_vals = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    entries = []
    for meta in MANAGED_ENV_KEYS:
        key = meta["key"]
        raw = os.getenv(key)
        if raw is None:
            raw = file_vals.get(key) or ""
        raw = raw.strip()
        entries.append(
            {
                **meta,
                "configured": bool(raw),
                "masked_value": mask_value(raw, meta["secret"]),
            }
        )
    return entries


def validate_env_updates(updates: dict[str, str]) -> list[str]:
    """Validate managed env updates before writing to .env; returns list of error messages."""
    errors: list[str] = []
    for k, raw in updates.items():
        if k not in ALLOWED_KEYS or raw is None:
            continue
        val = str(raw).strip()
        if not val or "•" in val:
            continue
        if k == "DEFAULT_DAILY_MAILBOX_CAP":
            try:
                cap = int(val)
                if not (1 <= cap <= 500):
                    errors.append("DEFAULT_DAILY_MAILBOX_CAP must be an integer between 1 and 500.")
            except ValueError:
                errors.append("DEFAULT_DAILY_MAILBOX_CAP must be an integer between 1 and 500.")
        elif k in ("DEFAULT_SEND_WINDOW_START", "DEFAULT_SEND_WINDOW_END"):
            if not _HHMM_RE.match(val):
                errors.append(f"{k} must be in HH:MM 24-hour format (e.g. 09:00).")
        elif k in _URL_KEYS:
            if not (val.startswith("http://") or val.startswith("https://") or val.startswith("socks5://")):
                errors.append(f"{k} must start with http:// or https://.")
        elif k == "SENDER_EMAIL":
            if not _EMAIL_RE.fullmatch(val):
                errors.append("SENDER_EMAIL must be a valid email address.")
    return errors


def save_env_updates(updates: dict[str, str], env_path: Path | None = None) -> list[str]:
    """Persist allowed key=value pairs into local .env and update os.environ.

    Skips values containing masking bullets so saving untouched masked fields never corrupts keys.
    """
    target = env_path or ENV_PATH
    existing_lines: list[str] = []
    if target.exists():
        existing_lines = target.read_text(encoding="utf-8").splitlines()
    elif (BASE_DIR / ".env.example").exists():
        existing_lines = (BASE_DIR / ".env.example").read_text(encoding="utf-8").splitlines()

    cleaned_updates: dict[str, str] = {}
    for k, v in updates.items():
        if k not in ALLOWED_KEYS:
            continue
        if v is None:
            continue
        val = str(v).strip()
        # Ignore masked placeholder echoes from the UI
        if "•" in val:
            continue
        # Strip newlines to avoid .env injection
        val = val.replace("\r", "").replace("\n", "")
        cleaned_updates[k] = val

    if not cleaned_updates:
        return []

    updated_keys: set[str] = set()
    new_lines: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key_part = stripped.split("=", 1)[0].strip()
            if key_part in cleaned_updates:
                new_lines.append(f"{key_part}={cleaned_updates[key_part]}")
                updated_keys.add(key_part)
                continue
        new_lines.append(line)

    for k, v in cleaned_updates.items():
        if k not in updated_keys:
            new_lines.append(f"{k}={v}")

    target.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

    # Apply immediately in current process
    for k, v in cleaned_updates.items():
        os.environ[k] = v

    return sorted(cleaned_updates.keys())
