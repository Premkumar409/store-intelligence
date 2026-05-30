from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.analytics import parse_ts
from app.models import HealthResponse
from app.storage import load_events


def health_status() -> HealthResponse:
    rows = load_events()
    last_by_store: dict[str, datetime] = {}
    for row in rows:
        ts = parse_ts(row["timestamp"])
        store_id = row["store_id"]
        if store_id not in last_by_store or ts > last_by_store[store_id]:
            last_by_store[store_id] = ts

    now = datetime.now(timezone.utc)
    stores: dict[str, dict[str, str | None]] = {}
    warnings: list[dict[str, str]] = []
    for store_id, ts in sorted(last_by_store.items()):
        lag = now - ts
        state = "STALE_FEED" if lag > timedelta(minutes=10) else "OK"
        stores[store_id] = {"last_event_timestamp": ts.isoformat().replace("+00:00", "Z"), "state": state}
        if state == "STALE_FEED":
            warnings.append({"store_id": store_id, "type": "STALE_FEED", "message": "No event received in over 10 minutes."})
    return HealthResponse(status="DEGRADED" if warnings else "OK", stores=stores, warnings=warnings)
