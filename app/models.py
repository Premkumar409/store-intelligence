from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventType(str, Enum):
    ENTRY = "ENTRY"
    EXIT = "EXIT"
    ZONE_ENTER = "ZONE_ENTER"
    ZONE_EXIT = "ZONE_EXIT"
    ZONE_DWELL = "ZONE_DWELL"
    BILLING_QUEUE_JOIN = "BILLING_QUEUE_JOIN"
    BILLING_QUEUE_ABANDON = "BILLING_QUEUE_ABANDON"
    REENTRY = "REENTRY"


class EventMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")

    queue_depth: int | None = None
    sku_zone: str | None = None
    session_seq: int | None = Field(default=None, ge=1)


class StoreEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1)
    store_id: str = Field(min_length=3)
    camera_id: str = Field(min_length=3)
    visitor_id: str = Field(min_length=3)
    event_type: EventType
    timestamp: datetime
    zone_id: str | None = None
    dwell_ms: int = Field(ge=0)
    is_staff: bool
    confidence: float = Field(ge=0.0, le=1.0)
    metadata: EventMetadata = Field(default_factory=EventMetadata)

    @field_validator("zone_id")
    @classmethod
    def normalize_zone_id(cls, value: str | None) -> str | None:
        if value == "":
            return None
        return value


class IngestRequest(BaseModel):
    events: list[dict[str, Any]] = Field(min_length=1, max_length=500)


class IngestAccepted(BaseModel):
    event_id: str
    status: str


class IngestRejected(BaseModel):
    index: int
    event_id: str | None = None
    errors: list[str]


class IngestResponse(BaseModel):
    accepted: int
    duplicates: int
    rejected: int
    results: list[IngestAccepted]
    errors: list[IngestRejected]


class StoreMetrics(BaseModel):
    store_id: str
    window_start: datetime | None
    window_end: datetime | None
    unique_visitors: int
    purchases: int
    conversion_rate: float
    avg_dwell_per_zone_ms: dict[str, float]
    current_queue_depth: int
    abandonment_rate: float
    data_confidence: str


class FunnelStage(BaseModel):
    stage: str
    count: int
    drop_off_pct: float


class FunnelResponse(BaseModel):
    store_id: str
    stages: list[FunnelStage]


class HeatmapZone(BaseModel):
    zone_id: str
    visits: int
    avg_dwell_ms: float
    score: int
    data_confidence: str


class HeatmapResponse(BaseModel):
    store_id: str
    zones: list[HeatmapZone]


class Anomaly(BaseModel):
    type: str
    severity: str
    message: str
    suggested_action: str
    observed_value: float | int | None = None


class HealthResponse(BaseModel):
    status: str
    stores: dict[str, dict[str, str | None]]
    warnings: list[dict[str, str]]
