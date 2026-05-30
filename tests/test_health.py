# PROMPT: Test the health endpoint for last-event timestamps per store and stale-feed warnings.
# CHANGES MADE: Asserted the structured warning shape instead of only checking top-level status.

from tests.conftest import event


def test_health_reports_stale_feed_warning(client):
    client.post("/events/ingest", json={"events": [event("h1", "VIS_1", "ENTRY", "2026-03-03T10:00:00Z")]})

    body = client.get("/health").json()

    assert body["status"] == "DEGRADED"
    assert body["stores"]["STORE_BLR_002"]["state"] == "STALE_FEED"
    assert body["warnings"][0]["type"] == "STALE_FEED"
