"""Contact extraction and email verification (Reacher HTTP API + MX/disposable fallback).

Upstream repo: https://github.com/reacherhq/check-if-email-exists (MIT)
- `extract_contacts()`: parses emails & social/link-in-bio URLs from bio/About/link-in-bio text.
- `verify_email()`: calls POST {REACHER_URL}/v0/check_email when REACHER_URL is set,
  otherwise runs built-in RFC syntax + disposable-domain list + dnspython MX lookup.
"""

from __future__ import annotations

import re
from typing import Any

import dns.resolver
import httpx

from app.config import Settings, get_settings

EMAIL_REGEX = re.compile(
    r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})(?![A-Za-z0-9._%+-])"
)
OBFUSCATED_EMAIL_REGEX = re.compile(
    r"([A-Za-z0-9._%+-]+)\s*(?:\[at\]|\(at\)|\sat\s)\s*([A-Za-z0-9-]+)\s*(?:\[dot\]|\(dot\)|\sdot\s)\s*([A-Za-z0-9.-]*[A-Za-z]{2,})",
    re.IGNORECASE,
)
URL_REGEX = re.compile(r"https?://[^\s<>\"')]+", re.IGNORECASE)

# Common disposable / throwaway email domains
DISPOSABLE_DOMAINS: set[str] = {
    "mailinator.com",
    "guerrillamail.com",
    "10minutemail.com",
    "tempmail.com",
    "temp-mail.org",
    "throwaway.email",
    "yopmail.com",
    "sharklasers.com",
    "trashmail.com",
    "getnada.com",
    "dispostable.com",
    "maildrop.cc",
    "mohmal.com",
    "fakeinbox.com",
    "mintemail.com",
}

ROLE_PREFIXES: set[str] = {
    "noreply",
    "no-reply",
    "donotreply",
    "support",
    "admin",
    "postmaster",
    "abuse",
    "webmaster",
}

DEMO_RESERVED_DOMAINS: set[str] = {"example.com", "example.org", "example.net"}


def _is_demo_domain(domain: str) -> bool:
    d = domain.lower().strip(".")
    return any(d == base or d.endswith("." + base) for base in DEMO_RESERVED_DOMAINS)


def extract_contacts(
    bio: str = "",
    about_text: str = "",
    links: list[str] | None = None,
    link_page_text: str = "",
    fetch_links: bool = False,
) -> dict[str, Any]:
    """Extract candidate emails and link-in-bio URLs from bio/About/link-in-bio text.

    `fetch_links` defaults to False so demo mode and tests never make outbound HTTP calls.
    """
    combined_chunks = [bio or "", about_text or "", link_page_text or ""]
    discovered_links: list[str] = list(links or [])

    for chunk in combined_chunks:
        for url in URL_REGEX.findall(chunk):
            cleaned = url.rstrip(".,;:!)")
            if cleaned not in discovered_links:
                discovered_links.append(cleaned)

    # Optionally fetch public link-in-bio pages when explicitly requested in live mode
    if fetch_links and discovered_links:
        for url in discovered_links[:2]:
            if any(dom in url.lower() for dom in ("example.com", "example.org", "example.net")):
                continue
            try:
                with httpx.Client(timeout=4.0, follow_redirects=True) as client:
                    resp = client.get(url, headers={"User-Agent": "OpenCreatorCRM/1.0"})
                    if resp.status_code == 200 and "text" in resp.headers.get("content-type", ""):
                        combined_chunks.append(resp.text[:40000])
            except Exception:
                continue

    text_blob = "\n".join(combined_chunks)
    emails: list[str] = []
    seen: set[str] = set()

    for match in EMAIL_REGEX.findall(text_blob):
        addr = match.lower().strip(".")
        # Skip common image/asset false positives
        if addr.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".css", ".js")):
            continue
        if addr not in seen:
            seen.add(addr)
            emails.append(addr)

    for local, dom, tld in OBFUSCATED_EMAIL_REGEX.findall(text_blob):
        addr = f"{local}@{dom}.{tld}".lower()
        if addr not in seen:
            seen.add(addr)
            emails.append(addr)

    return {
        "emails": emails,
        "primary_email": emails[0] if emails else None,
        "links": discovered_links,
        "source": "bio_and_links" if emails else None,
    }


def _verify_via_reacher(email: str, reacher_url: str, api_key: str) -> dict[str, Any]:
    endpoint = f"{reacher_url.rstrip('/')}/v0/check_email"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = api_key

    with httpx.Client(timeout=12.0) as client:
        resp = client.post(endpoint, json={"to_email": email}, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    raw_status = str(data.get("is_reachable", "unknown")).lower()
    mapping = {
        "safe": "safe",
        "risky": "risky",
        "invalid": "invalid",
        "unknown": "unknown",
    }
    status = mapping.get(raw_status, "unknown")
    return {
        "email": email,
        "status": status,
        "provider": "reacher",
        "syntax_valid": bool(data.get("syntax", {}).get("is_valid_syntax", True)),
        "mx_found": bool(data.get("mx", {}).get("accepts_mail", False)),
        "disposable": bool(data.get("misc", {}).get("is_disposable", False)),
        "role_account": bool(data.get("misc", {}).get("is_role_account", False)),
        "details": f"Verified by Reacher ({raw_status}).",
    }


def verify_email(email: str | None, settings: Settings | None = None) -> dict[str, Any]:
    """Verify an email via Reacher HTTP API if configured, else syntax + disposable + MX lookup."""
    if not email or not email.strip():
        return {
            "email": None,
            "status": "unknown",
            "provider": "none",
            "syntax_valid": False,
            "mx_found": False,
            "disposable": False,
            "role_account": False,
            "details": "No email address on file.",
        }

    addr = email.strip().lower()
    syntax_ok = bool(EMAIL_REGEX.fullmatch(addr))
    if not syntax_ok:
        return {
            "email": addr,
            "status": "invalid",
            "provider": "builtin_mx",
            "syntax_valid": False,
            "mx_found": False,
            "disposable": False,
            "role_account": False,
            "details": "Failed RFC syntax check.",
        }

    local_part, domain = addr.rsplit("@", 1)
    is_disposable = domain in DISPOSABLE_DOMAINS
    is_role = local_part in ROLE_PREFIXES

    if is_disposable:
        return {
            "email": addr,
            "status": "invalid",
            "provider": "builtin_mx",
            "syntax_valid": True,
            "mx_found": False,
            "disposable": True,
            "role_account": is_role,
            "details": f"Disposable email domain detected ({domain}).",
        }

    cfg = settings or get_settings()

    # Never send RFC 2606 example.com demo addresses to external Reacher or live DNS.
    if _is_demo_domain(domain):
        if "bounced" in local_part or "invalid" in local_part:
            status = "invalid"
            details = "Demo synthetic mailbox flagged invalid (undeliverable)."
        elif is_role or "catchall" in local_part or "info" in local_part or "mgmt" in local_part:
            status = "risky"
            details = "Demo synthetic mailbox flagged risky (role/catch-all address)."
        else:
            status = "safe"
            details = "Demo synthetic mailbox verified safe (RFC 2606 example domain; no external SMTP/DNS call made)."
        return {
            "email": addr,
            "status": status,
            "provider": "demo_verifier",
            "syntax_valid": True,
            "mx_found": status != "invalid",
            "disposable": False,
            "role_account": is_role,
            "details": details,
        }

    # Live Reacher HTTP API when REACHER_URL is set
    if cfg.reacher_url:
        try:
            return _verify_via_reacher(addr, cfg.reacher_url, cfg.reacher_api_key)
        except Exception as exc:
            # Fall through to built-in MX check while noting the Reacher error
            reacher_err = str(exc)
        else:
            reacher_err = ""
    else:
        reacher_err = ""

    # Built-in fallback: dnspython MX lookup
    mx_hosts: list[str] = []
    mx_error = ""
    try:
        resolver = dns.resolver.Resolver()
        resolver.lifetime = 3.0
        resolver.timeout = 2.0
        answers = resolver.resolve(domain, "MX")
        mx_hosts = [str(r.exchange).rstrip(".") for r in answers]
    except dns.resolver.NXDOMAIN:
        return {
            "email": addr,
            "status": "invalid",
            "provider": "builtin_mx",
            "syntax_valid": True,
            "mx_found": False,
            "disposable": False,
            "role_account": is_role,
            "details": f"Domain {domain} does not exist (NXDOMAIN).",
        }
    except (dns.resolver.NoAnswer, dns.resolver.NoNameservers):
        return {
            "email": addr,
            "status": "invalid",
            "provider": "builtin_mx",
            "syntax_valid": True,
            "mx_found": False,
            "disposable": False,
            "role_account": is_role,
            "details": f"No MX records published for {domain}.",
        }
    except Exception as exc:
        mx_error = str(exc)

    if mx_hosts:
        status = "risky" if is_role else "safe"
        details = f"Syntax valid & {len(mx_hosts)} MX record(s) found ({mx_hosts[0]})."
        if reacher_err:
            details += f" (Reacher unreachable, used MX fallback: {reacher_err[:80]})"
        return {
            "email": addr,
            "status": status,
            "provider": "builtin_mx",
            "syntax_valid": True,
            "mx_found": True,
            "disposable": False,
            "role_account": is_role,
            "mx_hosts": mx_hosts[:3],
            "details": details,
        }

    return {
        "email": addr,
        "status": "unknown",
        "provider": "builtin_mx",
        "syntax_valid": True,
        "mx_found": False,
        "disposable": False,
        "role_account": is_role,
        "details": f"DNS lookup inconclusive ({mx_error or 'timeout'}).",
    }
