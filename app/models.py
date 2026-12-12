"""Pydantic models for Open Creator CRM API requests & responses."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

PlatformType = Literal["youtube", "tiktok", "instagram"]
StageType = Literal["found", "contacted", "replied", "agreed", "seeded", "posted"]

_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_SIMPLE_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _validate_hhmm(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not _HHMM_RE.match(cleaned):
        raise ValueError(f"{field_name} must be in HH:MM 24-hour format (00:00–23:59).")
    return cleaned


class DiscoverRequest(BaseModel):
    platform: PlatformType = "youtube"
    keywords: list[str] = Field(min_length=1, max_length=10)
    min_followers: int = Field(default=5000, ge=0, le=1_000_000_000)
    max_followers: int = Field(default=500000, ge=100, le=1_000_000_000)
    limit: int = Field(default=10, ge=1, le=50)

    @field_validator("keywords")
    @classmethod
    def validate_keywords(cls, v: list[str]) -> list[str]:
        cleaned = [k.strip() for k in v if isinstance(k, str) and k.strip()]
        if not cleaned:
            raise ValueError("Provide at least one non-empty keyword, hashtag, or handle.")
        return cleaned

    @model_validator(mode="after")
    def validate_follower_range(self) -> "DiscoverRequest":
        if self.min_followers > self.max_followers:
            raise ValueError("min_followers cannot be greater than max_followers.")
        return self


class CreatorCreate(BaseModel):
    platform: PlatformType
    handle: str = Field(min_length=1, max_length=80)
    display_name: str = Field(min_length=1, max_length=120)
    niche: str = Field(default="waterproof-jewelry", min_length=1, max_length=80)
    country_guess: str = Field(default="US", min_length=1, max_length=16)
    followers: int = Field(default=10000, ge=0, le=1_000_000_000)
    avg_views: int = Field(default=4500, ge=0, le=1_000_000_000)
    engagement_rate: float = Field(default=3.5, ge=0.0, le=100.0)
    bio: str = Field(default="", max_length=4000)
    links: list[str] = Field(default_factory=list, max_length=20)
    email: str | None = Field(default=None, max_length=254)
    notes: str = Field(default="", max_length=4000)

    @field_validator("handle")
    @classmethod
    def clean_handle(cls, v: str) -> str:
        cleaned = v.strip().lstrip("@").strip()
        if not cleaned:
            raise ValueError("handle must contain at least one non-@ character.")
        if any(ch.isspace() for ch in cleaned):
            raise ValueError("handle cannot contain whitespace.")
        return cleaned

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("display_name cannot be blank.")
        return cleaned

    @field_validator("niche", "country_guess")
    @classmethod
    def clean_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip().lower()
        if not cleaned:
            return None
        if not _SIMPLE_EMAIL_RE.fullmatch(cleaned):
            raise ValueError("email must be a valid email address.")
        return cleaned


class CreatorUpdate(BaseModel):
    stage: StageType | None = None
    email: str | None = Field(default=None, max_length=254)
    notes: str | None = Field(default=None, max_length=4000)
    niche: str | None = Field(default=None, min_length=1, max_length=80)
    discount_code: str | None = Field(default=None, max_length=64)
    attributed_views: int | None = Field(default=None, ge=0, le=1_000_000_000)
    attributed_orders: int | None = Field(default=None, ge=0, le=100_000_000)
    attributed_revenue: float | None = Field(default=None, ge=0.0, le=1_000_000_000.0)
    seeding_cost: float | None = Field(default=None, ge=0.0, le=1_000_000.0)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip().lower()
        if not cleaned:
            return None
        if not _SIMPLE_EMAIL_RE.fullmatch(cleaned):
            raise ValueError("email must be a valid email address.")
        return cleaned

    @field_validator("niche")
    @classmethod
    def clean_niche(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("niche cannot be blank.")
        return cleaned

    @field_validator("discount_code")
    @classmethod
    def clean_discount_code(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class SequenceStep(BaseModel):
    step: int = Field(ge=1, le=10)
    delay_days: int = Field(default=0, ge=0, le=60)
    subject: str = Field(min_length=1, max_length=240)
    body: str = Field(min_length=1, max_length=5000)

    @field_validator("subject", "body")
    @classmethod
    def non_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Step subject and body cannot be blank.")
        return v


class SequenceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=1000)
    product_name: str = Field(default="Solmere 18k Waterproof Rope Chain & Pearl Hoop Set", max_length=240)
    steps: list[SequenceStep] = Field(min_length=1, max_length=5)
    send_window_start: str = "09:00"
    send_window_end: str = "17:00"
    daily_cap: int = Field(default=40, ge=1, le=500)
    auto_stop_on_reply: bool = True
    active: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Sequence name cannot be blank.")
        return cleaned

    @field_validator("send_window_start")
    @classmethod
    def check_start(cls, v: str) -> str:
        return _validate_hhmm(v, "send_window_start")

    @field_validator("send_window_end")
    @classmethod
    def check_end(cls, v: str) -> str:
        return _validate_hhmm(v, "send_window_end")


class SequenceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    product_name: str | None = Field(default=None, max_length=240)
    steps: list[SequenceStep] | None = Field(default=None, min_length=1, max_length=5)
    send_window_start: str | None = None
    send_window_end: str | None = None
    daily_cap: int | None = Field(default=None, ge=1, le=500)
    auto_stop_on_reply: bool | None = None
    active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Sequence name cannot be blank.")
        return cleaned

    @field_validator("send_window_start")
    @classmethod
    def check_start(cls, v: str | None) -> str | None:
        return None if v is None else _validate_hhmm(v, "send_window_start")

    @field_validator("send_window_end")
    @classmethod
    def check_end(cls, v: str | None) -> str | None:
        return None if v is None else _validate_hhmm(v, "send_window_end")


class SequencePreviewRequest(BaseModel):
    creator_id: int | None = Field(default=None, ge=1)
    step_number: int = Field(default=1, ge=1, le=10)


class SequenceEnrollRequest(BaseModel):
    creator_ids: list[int] = Field(min_length=1, max_length=200)


class SeedingCreateRequest(BaseModel):
    product_name: str = Field(default="Solmere 18k Waterproof Rope Chain & Pearl Hoop Set", min_length=1, max_length=240)
    sku: str = Field(default="SLM-ROPE-18K-SET", min_length=1, max_length=80)
    estimated_cogs: float = Field(default=28.0, ge=0.0, le=100_000.0)
    notes: str = Field(default="", max_length=2000)

    @field_validator("product_name", "sku")
    @classmethod
    def non_blank(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned


class SeedingUpdateRequest(BaseModel):
    status: Literal["pending_approval", "approved", "shipped", "cancelled"] | None = None
    shipping_address_status: str | None = Field(default=None, min_length=1, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)


class OutboxReplyRequest(BaseModel):
    reply_snippet: str = Field(
        default="Hey! Love the waterproof pieces — I'd be happy to try the set and feature it in my next GRWM.",
        min_length=1,
        max_length=2000,
    )

    @field_validator("reply_snippet")
    @classmethod
    def clean_snippet(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("reply_snippet cannot be blank.")
        return cleaned


class KrayinWebhookPayload(BaseModel):
    event: str = Field(default="lead.stage_updated", min_length=1, max_length=120)
    lead_id: str | int | None = None
    creator_id: int | None = Field(default=None, ge=1)
    email: str | None = Field(default=None, max_length=254)
    stage: str = Field(default="replied", min_length=1, max_length=80)
    raw: dict[str, Any] = Field(default_factory=dict)


class SettingsSaveRequest(BaseModel):
    values: dict[str, str]
