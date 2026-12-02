"""Data models for sudden outage monitoring (docs/CONTRACTS.md, section 2 & 5)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

OutageState = Literal["none", "suspected", "confirmed"]
RiskLevel = Literal["low", "elevated", "high"]
ReportState = Literal["off", "on"]
SourceKind = Literal["schedule_emergency", "official_channel", "user_reports", "air_alert"]
TextMessageType = Literal["new_schedule", "schedule_change", "emergency_outage", "restoration", "offtopic"]


class OutageSourceOut(BaseModel):
    kind: SourceKind
    label_uk: str
    label_en: str
    observed_at: datetime
    url: str | None = None


class OutageStatusResponse(BaseModel):
    region: str
    queue: str
    state: OutageState
    since: datetime | None = None
    sources: list[OutageSourceOut] = Field(default_factory=list)
    alert_active: bool = False
    risk: RiskLevel = "low"
    updated_at: datetime


class OutageReportRequest(BaseModel):
    region: str
    queue: str = Field(min_length=1, max_length=16)
    state: ReportState
    device_id_hash: str = Field(
        min_length=16,
        max_length=128,
        pattern=r"^[A-Za-z0-9_\-]+$",
        description="Client-side pseudonymous SHA-256 hash; never raw device PII",
    )


class TextEntities(BaseModel):
    region: str | None = None
    places: list[str] = Field(default_factory=list)
    queues: list[str] = Field(default_factory=list)
    start: str | None = None
    end: str | None = None


class TextClassification(BaseModel):
    type: TextMessageType
    entities: TextEntities = Field(default_factory=TextEntities)
    confidence: float = Field(ge=0.0, le=1.0)
