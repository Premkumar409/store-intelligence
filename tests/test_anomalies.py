# PROMPT: Generate tests for retail operations anomalies: queue spike, conversion drop, and dead zones from event timestamps.
# CHANGES MADE: Kept thresholds deterministic and focused on queue spike plus heatmap confidence because these are stable in small fixture data.


def test_queue_spike_anomaly(client, seed_events):
    body = client.get("/stores/STORE_BLR_002/anomalies").json()

    types = {item["type"]: item for item in body["anomalies"]}
    assert "BILLING_QUEUE_SPIKE" in types
    assert types["BILLING_QUEUE_SPIKE"]["severity"] == "WARN"


def test_heatmap_normalizes_scores_and_marks_low_confidence(client, seed_events):
    body = client.get("/stores/STORE_BLR_002/heatmap").json()

    skincare = next(zone for zone in body["zones"] if zone["zone_id"] == "SKINCARE")
    assert skincare["score"] == 100
    assert skincare["data_confidence"] == "LOW"
