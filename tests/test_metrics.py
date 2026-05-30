# PROMPT: Test store metrics for retail CCTV-derived events, including staff exclusion, conversion from POS correlation, and zero-traffic handling.
# CHANGES MADE: Added a regression check for zero-purchase stores so conversion_rate never returns null or divides by zero.

from tests.conftest import event


def test_metrics_excludes_staff_and_correlates_purchase(client, seed_events):
    response = client.get("/stores/STORE_BLR_002/metrics")

    assert response.status_code == 200
    body = response.json()
    assert body["unique_visitors"] == 2
    assert body["purchases"] == 1
    assert body["conversion_rate"] == 0.5
    assert body["avg_dwell_per_zone_ms"]["SKINCARE"] == 60000
    assert body["current_queue_depth"] == 6


def test_empty_store_metrics_are_zero_not_null(client):
    response = client.get("/stores/EMPTY/metrics")

    assert response.status_code == 200
    body = response.json()
    assert body["unique_visitors"] == 0
    assert body["conversion_rate"] == 0.0
    assert body["avg_dwell_per_zone_ms"] == {}


def test_all_staff_clip_does_not_count_customers(client):
    payload = {"events": [event("staff-1", "VIS_STAFF", "ENTRY", "2026-03-03T10:00:00Z", is_staff=True)]}
    client.post("/events/ingest", json=payload)

    body = client.get("/stores/STORE_BLR_002/metrics").json()

    assert body["unique_visitors"] == 0
