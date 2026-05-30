import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.main import app
from app.storage import init_db, upsert_transaction


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("STORE_INTEL_DB", str(tmp_path / "test.sqlite3"))
    init_db()
    return TestClient(app)


def event(event_id, visitor_id, event_type, ts, zone_id=None, dwell_ms=0, is_staff=False, queue_depth=None):
    return {
        "event_id": event_id,
        "store_id": "STORE_BLR_002",
        "camera_id": "CAM_ENTRY_01" if event_type in {"ENTRY", "EXIT", "REENTRY"} else "CAM_FLOOR_01",
        "visitor_id": visitor_id,
        "event_type": event_type,
        "timestamp": ts,
        "zone_id": zone_id,
        "dwell_ms": dwell_ms,
        "is_staff": is_staff,
        "confidence": 0.91,
        "metadata": {"queue_depth": queue_depth, "sku_zone": zone_id, "session_seq": 1},
    }


@pytest.fixture()
def seed_events(client):
    events = [
        event("e1", "VIS_1", "ENTRY", "2026-03-03T10:00:00Z"),
        event("e2", "VIS_1", "ZONE_ENTER", "2026-03-03T10:01:00Z", "SKINCARE"),
        event("e3", "VIS_1", "ZONE_DWELL", "2026-03-03T10:01:30Z", "SKINCARE", 60000),
        event("e4", "VIS_1", "BILLING_QUEUE_JOIN", "2026-03-03T10:04:00Z", "BILLING", queue_depth=6),
        event("e5", "VIS_1", "EXIT", "2026-03-03T10:08:00Z"),
        event("e6", "VIS_2", "ENTRY", "2026-03-03T10:03:00Z"),
        event("e7", "VIS_2", "ZONE_ENTER", "2026-03-03T10:04:00Z", "MAKEUP"),
        event("e8", "VIS_2", "BILLING_QUEUE_ABANDON", "2026-03-03T10:06:00Z", "BILLING"),
        event("e9", "VIS_STAFF", "ENTRY", "2026-03-03T10:05:00Z", is_staff=True),
        event("e10", "VIS_STAFF", "ZONE_DWELL", "2026-03-03T10:05:30Z", "SKINCARE", 120000, is_staff=True),
    ]
    client.post("/events/ingest", json={"events": events})
    upsert_transaction("STORE_BLR_002", "TXN_1", "2026-03-03T10:05:30Z", 1200)
    return events
