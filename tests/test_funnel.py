# PROMPT: Create funnel tests that use visitor sessions rather than raw event counts and verify re-entry does not double-count a visitor.
# CHANGES MADE: Made the re-entry assertion explicit by ingesting ENTRY and REENTRY for the same visitor_id.

from tests.conftest import event


def test_funnel_counts_sessions_and_dropoff(client, seed_events):
    body = client.get("/stores/STORE_BLR_002/funnel").json()

    stages = {stage["stage"]: stage for stage in body["stages"]}
    assert stages["Entry"]["count"] == 2
    assert stages["Zone Visit"]["count"] == 2
    assert stages["Billing Queue"]["count"] == 2
    assert stages["Purchase"]["count"] == 1
    assert stages["Purchase"]["drop_off_pct"] == 50.0


def test_reentry_does_not_double_count_visitor(client):
    payload = {
        "events": [
            event("r1", "VIS_1", "ENTRY", "2026-03-03T10:00:00Z"),
            event("r2", "VIS_1", "EXIT", "2026-03-03T10:05:00Z"),
            event("r3", "VIS_1", "REENTRY", "2026-03-03T10:06:00Z"),
        ]
    }
    client.post("/events/ingest", json=payload)

    stages = {stage["stage"]: stage for stage in client.get("/stores/STORE_BLR_002/funnel").json()["stages"]}

    assert stages["Entry"]["count"] == 1
