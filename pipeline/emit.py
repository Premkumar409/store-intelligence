from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable


@dataclass
class Event:
    event_id: str
    store_id: str
    camera_id: str
    visitor_id: str
    event_type: str
    timestamp: str
    zone_id: str | None
    dwell_ms: int
    is_staff: bool
    confidence: float
    metadata: dict[str, Any] = field(default_factory=dict)


def make_event(
    *,
    store_id: str,
    camera_id: str,
    visitor_id: str,
    event_type: str,
    timestamp: datetime,
    zone_id: str | None = None,
    dwell_ms: int = 0,
    is_staff: bool = False,
    confidence: float = 0.9,
    metadata: dict[str, Any] | None = None,
) -> Event:
    return Event(
        event_id=str(uuid.uuid4()),
        store_id=store_id,
        camera_id=camera_id,
        visitor_id=visitor_id,
        event_type=event_type,
        timestamp=timestamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        zone_id=zone_id,
        dwell_ms=dwell_ms,
        is_staff=is_staff,
        confidence=round(confidence, 3),
        metadata=metadata or {"queue_depth": None, "sku_zone": zone_id, "session_seq": 1},
    )


def write_jsonl(events: Iterable[Event], output_path: str) -> int:
    count = 0
    with open(output_path, "w", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps(asdict(event), sort_keys=True) + "\n")
            count += 1
    return count
