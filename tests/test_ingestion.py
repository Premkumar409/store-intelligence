# PROMPT: Generate tests for a FastAPI retail event ingestion endpoint that validates batches, supports partial success, and is idempotent by event_id.
# CHANGES MADE: Tightened assertions around duplicate accounting and malformed-event error paths to match this implementation's response contract.

from tests.conftest import event


def test_ingest_is_idempotent(client):
    payload = {"events": [event("dup-1", "VIS_1", "ENTRY", "2026-03-03T10:00:00Z")]}

    first = client.post("/events/ingest", json=payload)
    second = client.post("/events/ingest", json=payload)

    assert first.status_code == 200
    assert first.json()["accepted"] == 1
    assert second.status_code == 200
    assert second.json()["accepted"] == 0
    assert second.json()["duplicates"] == 1


def test_ingest_returns_partial_success_for_malformed_events(client):
    payload = {
        "events": [
            event("ok-1", "VIS_1", "ENTRY", "2026-03-03T10:00:00Z"),
            {"event_id": "bad-1", "event_type": "ENTRY"},
        ]
    }

    response = client.post("/events/ingest", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["accepted"] == 1
    assert body["rejected"] == 1
    assert body["errors"][0]["event_id"] == "bad-1"
