# PROMPT: Generate tests for a retail CCTV event simulator pipeline, including session re-entry, JSONL emission, and POS correlation output.
# CHANGES MADE: Added deterministic checks for schema-shaped output and direct CLI helpers so coverage includes the pipeline path used in README.

import json
from datetime import datetime, timezone

from app.cli import ingest_jsonl
from app.pos import load_pos_csv
from pipeline.detect import emit_pos, simulated_events, video_events
from pipeline.emit import write_jsonl
from pipeline.tracker import SessionTracker


def test_simulated_pipeline_writes_schema_events_and_pos(tmp_path, monkeypatch):
    monkeypatch.setenv("STORE_INTEL_DB", str(tmp_path / "pipeline.sqlite3"))
    events = simulated_events("STORE_BLR_002", datetime(2026, 3, 3, 10, 0, tzinfo=timezone.utc), sessions=8)
    event_path = tmp_path / "events.jsonl"
    pos_path = tmp_path / "pos.csv"

    assert write_jsonl(events, str(event_path)) == len(events)
    assert emit_pos(events, str(pos_path)) > 0

    first = json.loads(event_path.read_text(encoding="utf-8").splitlines()[0])
    assert first["store_id"] == "STORE_BLR_002"
    assert first["event_type"] in {"ENTRY", "REENTRY"}
    assert "confidence" in first

    assert ingest_jsonl(str(event_path)) == len(events)
    assert load_pos_csv(str(pos_path)) > 0
    assert ingest_jsonl(str(event_path)) == 0


def test_tracker_marks_reentry_within_window():
    tracker = SessionTracker(reentry_window_seconds=120)
    first_seen = datetime(2026, 3, 3, 10, 0, tzinfo=timezone.utc)

    visitor_id, is_reentry = tracker.assign("raw-1", first_seen)
    tracker.mark_exit("raw-1", first_seen)
    same_visitor_id, second_is_reentry = tracker.assign("raw-1", first_seen.replace(minute=1))

    assert visitor_id == same_visitor_id
    assert is_reentry is False
    assert second_is_reentry is True


def test_video_mode_maps_motion_segments_to_events(tmp_path, monkeypatch):
    video = tmp_path / "CAM 3.mp4"
    video.write_bytes(b"placeholder")

    monkeypatch.setattr("pipeline.detect._motion_segments", lambda *_: ([(4.0, 42.0, 12.0)], 60.0))

    events = video_events(str(tmp_path), "STORE_BLR_002", datetime(2026, 3, 3, 10, 0, tzinfo=timezone.utc))

    assert events[0].camera_id == "CAM_BILLING_01"
    assert events[0].event_type == "BILLING_QUEUE_JOIN"
    assert events[0].metadata["queue_depth"] == 4
    assert events[1].event_type == "ZONE_DWELL"
