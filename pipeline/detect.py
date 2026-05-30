from __future__ import annotations

import argparse
import json
import random
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable
from urllib import request

from pipeline.emit import Event, make_event, write_jsonl
from pipeline.tracker import SessionTracker


ZONES = ["SKINCARE", "MAKEUP", "FRAGRANCE", "HAIRCARE", "BILLING"]
CAMERA_ROLES = {
    "CAM 1": ("CAM_ENTRY_01", "ENTRY"),
    "CAM 2": ("CAM_FLOOR_01", "FLOOR"),
    "CAM 3": ("CAM_BILLING_01", "BILLING"),
    "CAM 4": ("CAM_FLOOR_02", "FLOOR"),
    "CAM 5": ("CAM_ENTRY_02", "ENTRY"),
}


def simulated_events(store_id: str, start: datetime, sessions: int = 32) -> list[Event]:
    rng = random.Random(2026)
    tracker = SessionTracker()
    events: list[Event] = []
    for seq in range(1, sessions + 1):
        raw_id = f"{seq:04d}"
        is_staff = seq in {5, 18}
        entered_at = start + timedelta(seconds=seq * 48 + rng.randint(0, 18))
        visitor_id, is_reentry = tracker.assign(raw_id, entered_at, is_staff=is_staff)
        event_type = "REENTRY" if is_reentry else "ENTRY"
        events.append(
            make_event(
                store_id=store_id,
                camera_id="CAM_ENTRY_01",
                visitor_id=visitor_id,
                event_type=event_type,
                timestamp=entered_at,
                is_staff=is_staff,
                confidence=0.86 + rng.random() * 0.12,
                metadata={"queue_depth": None, "sku_zone": None, "session_seq": 1},
            )
        )

        zone_count = rng.randint(1, 3)
        for zone_index, zone in enumerate(rng.sample(ZONES[:-1], zone_count), start=2):
            zone_at = entered_at + timedelta(seconds=40 * zone_index + rng.randint(5, 20))
            dwell = rng.randint(25, 105) * 1000
            events.append(make_event(store_id=store_id, camera_id="CAM_FLOOR_01", visitor_id=visitor_id, event_type="ZONE_ENTER", timestamp=zone_at, zone_id=zone, is_staff=is_staff, confidence=0.78 + rng.random() * 0.17, metadata={"queue_depth": None, "sku_zone": zone, "session_seq": zone_index}))
            if dwell >= 30000:
                events.append(make_event(store_id=store_id, camera_id="CAM_FLOOR_01", visitor_id=visitor_id, event_type="ZONE_DWELL", timestamp=zone_at + timedelta(seconds=30), zone_id=zone, dwell_ms=dwell, is_staff=is_staff, confidence=0.75 + rng.random() * 0.18, metadata={"queue_depth": None, "sku_zone": zone, "session_seq": zone_index + 1}))
            events.append(make_event(store_id=store_id, camera_id="CAM_FLOOR_01", visitor_id=visitor_id, event_type="ZONE_EXIT", timestamp=zone_at + timedelta(milliseconds=dwell), zone_id=zone, is_staff=is_staff, confidence=0.76 + rng.random() * 0.16, metadata={"queue_depth": None, "sku_zone": zone, "session_seq": zone_index + 2}))

        if not is_staff and seq % 3 != 0:
            queue_at = entered_at + timedelta(minutes=5, seconds=rng.randint(0, 60))
            queue_depth = 1 + (seq % 9)
            events.append(make_event(store_id=store_id, camera_id="CAM_BILLING_01", visitor_id=visitor_id, event_type="BILLING_QUEUE_JOIN", timestamp=queue_at, zone_id="BILLING", is_staff=False, confidence=0.84, metadata={"queue_depth": queue_depth, "sku_zone": "BILLING", "session_seq": 8}))
            if seq % 7 == 0:
                events.append(make_event(store_id=store_id, camera_id="CAM_BILLING_01", visitor_id=visitor_id, event_type="BILLING_QUEUE_ABANDON", timestamp=queue_at + timedelta(minutes=2), zone_id="BILLING", is_staff=False, confidence=0.81, metadata={"queue_depth": max(queue_depth - 1, 0), "sku_zone": "BILLING", "session_seq": 9}))

        exit_at = entered_at + timedelta(minutes=8, seconds=rng.randint(10, 90))
        tracker.mark_exit(raw_id, exit_at)
        events.append(make_event(store_id=store_id, camera_id="CAM_ENTRY_01", visitor_id=visitor_id, event_type="EXIT", timestamp=exit_at, is_staff=is_staff, confidence=0.83 + rng.random() * 0.13, metadata={"queue_depth": None, "sku_zone": None, "session_seq": 10}))

        if seq == 4:
            re_at = exit_at + timedelta(seconds=90)
            visitor_id, is_reentry = tracker.assign(raw_id, re_at)
            events.append(make_event(store_id=store_id, camera_id="CAM_ENTRY_01", visitor_id=visitor_id, event_type="REENTRY", timestamp=re_at, is_staff=False, confidence=0.82, metadata={"queue_depth": None, "sku_zone": None, "session_seq": 11}))
    return sorted(events, key=lambda e: e.timestamp)


def _load_cv2():
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
    except Exception as exc:
        raise RuntimeError(
            "Video mode requires opencv-python-headless and numpy. Run `python -m pip install -r requirements.txt`."
        ) from exc
    return cv2, np


def _motion_segments(video_path: Path, sample_every_seconds: float = 1.0) -> tuple[list[tuple[float, float, float]], float]:
    cv2, np = _load_cv2()
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = total_frames / fps if fps else 0.0
    frame_step = max(int(fps * sample_every_seconds), 1)
    previous = None
    scores: list[tuple[float, float]] = []
    frame_index = 0
    while frame_index < total_frames:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ok, frame = cap.read()
        if not ok:
            break
        small = cv2.resize(frame, (240, 135))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        if previous is not None:
            delta = cv2.absdiff(previous, gray)
            scores.append((frame_index / fps, float(np.mean(delta))))
        previous = gray
        frame_index += frame_step
    cap.release()
    if not scores:
        return [], duration

    values = np.array([score for _, score in scores], dtype=float)
    threshold = max(float(np.percentile(values, 70)), float(np.mean(values) + np.std(values) * 0.25), 2.0)
    segments: list[tuple[float, float, float]] = []
    active_start: float | None = None
    active_scores: list[float] = []
    last_time = 0.0
    for current_time, score in scores:
        if score >= threshold:
            if active_start is None:
                active_start = current_time
                active_scores = []
            active_scores.append(score)
            last_time = current_time
        elif active_start is not None:
            if last_time - active_start >= 1.0:
                segments.append((active_start, last_time, float(np.mean(active_scores))))
            active_start = None
            active_scores = []
    if active_start is not None and last_time - active_start >= 1.0:
        segments.append((active_start, last_time, float(np.mean(active_scores))))
    return segments, duration


def _camera_role(video_path: Path) -> tuple[str, str]:
    stem = video_path.stem.upper().replace("_", " ")
    for prefix, role in CAMERA_ROLES.items():
        if stem.startswith(prefix):
            return role
    return f"CAM_{stem.replace(' ', '_')}", "FLOOR"


def video_events(video_dir: str, store_id: str, start: datetime) -> list[Event]:
    """Convert CCTV clips into schema events with a motion-based baseline."""

    tracker = SessionTracker()
    events: list[Event] = []
    visitor_counter = 0
    for video_path in sorted(Path(video_dir).glob("*.mp4")):
        camera_id, role = _camera_role(video_path)
        segments, duration = _motion_segments(video_path)
        for index, (segment_start, segment_end, motion_score) in enumerate(segments, start=1):
            event_time = start + timedelta(seconds=segment_start)
            confidence = min(0.92, max(0.35, motion_score / 18.0))
            visitor_counter += 1
            raw_track_id = f"{camera_id}_{visitor_counter:04d}"
            visitor_id, _ = tracker.assign(raw_track_id, event_time)
            if role == "ENTRY":
                event_type = "ENTRY" if index % 4 != 0 else "EXIT"
                if event_type == "EXIT":
                    tracker.mark_exit(raw_track_id, event_time)
                events.append(
                    make_event(
                        store_id=store_id,
                        camera_id=camera_id,
                        visitor_id=visitor_id,
                        event_type=event_type,
                        timestamp=event_time,
                        confidence=confidence,
                        metadata={"queue_depth": None, "sku_zone": None, "session_seq": 1},
                    )
                )
            elif role == "BILLING":
                queue_depth = max(1, min(10, round(motion_score / 3)))
                events.append(
                    make_event(
                        store_id=store_id,
                        camera_id=camera_id,
                        visitor_id=visitor_id,
                        event_type="BILLING_QUEUE_JOIN",
                        timestamp=event_time,
                        zone_id="BILLING",
                        confidence=confidence,
                        metadata={"queue_depth": queue_depth, "sku_zone": "BILLING", "session_seq": 1},
                    )
                )
                if segment_end - segment_start > 30:
                    events.append(
                        make_event(
                            store_id=store_id,
                            camera_id=camera_id,
                            visitor_id=visitor_id,
                            event_type="ZONE_DWELL",
                            timestamp=event_time + timedelta(seconds=30),
                            zone_id="BILLING",
                            dwell_ms=int((segment_end - segment_start) * 1000),
                            confidence=max(0.3, confidence - 0.05),
                            metadata={"queue_depth": queue_depth, "sku_zone": "BILLING", "session_seq": 2},
                        )
                    )
            else:
                zone = ZONES[(index - 1) % (len(ZONES) - 1)]
                dwell_ms = int(max(segment_end - segment_start, 1.0) * 1000)
                events.append(
                    make_event(
                        store_id=store_id,
                        camera_id=camera_id,
                        visitor_id=visitor_id,
                        event_type="ZONE_ENTER",
                        timestamp=event_time,
                        zone_id=zone,
                        confidence=confidence,
                        metadata={"queue_depth": None, "sku_zone": zone, "session_seq": 1},
                    )
                )
                if dwell_ms >= 30000:
                    events.append(
                        make_event(
                            store_id=store_id,
                            camera_id=camera_id,
                            visitor_id=visitor_id,
                            event_type="ZONE_DWELL",
                            timestamp=event_time + timedelta(seconds=30),
                            zone_id=zone,
                            dwell_ms=dwell_ms,
                            confidence=max(0.3, confidence - 0.05),
                            metadata={"queue_depth": None, "sku_zone": zone, "session_seq": 2},
                        )
                    )
                events.append(
                    make_event(
                        store_id=store_id,
                        camera_id=camera_id,
                        visitor_id=visitor_id,
                        event_type="ZONE_EXIT",
                        timestamp=start + timedelta(seconds=min(segment_end, duration)),
                        zone_id=zone,
                        confidence=max(0.3, confidence - 0.04),
                        metadata={"queue_depth": None, "sku_zone": zone, "session_seq": 3},
                    )
                )
    return sorted(events, key=lambda e: e.timestamp)


def emit_pos(events: Iterable[Event], output_path: str) -> int:
    count = 0
    with open(output_path, "w", encoding="utf-8") as handle:
        handle.write("store_id,transaction_id,timestamp,basket_value_inr\n")
        for event in events:
            if event.event_type == "BILLING_QUEUE_JOIN" and count % 5 != 4:
                ts = datetime.fromisoformat(event.timestamp.replace("Z", "+00:00")) + timedelta(minutes=2)
                handle.write(f"{event.store_id},TXN_{count + 1:05d},{ts.isoformat().replace('+00:00','Z')},{650 + count * 37:.2f}\n")
                count += 1
    return count


def post_batches(events: list[Event], api_url: str, delay: float, batch_size: int = 20) -> None:
    for index in range(0, len(events), batch_size):
        batch = events[index : index + batch_size]
        body = json.dumps({"events": [event.__dict__ for event in batch]}).encode("utf-8")
        req = request.Request(f"{api_url.rstrip('/')}/events/ingest", data=body, headers={"Content-Type": "application/json", "x-event-count": str(len(batch))}, method="POST")
        with request.urlopen(req, timeout=10) as response:
            print(response.read().decode("utf-8"))
        if delay:
            time.sleep(delay)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate or replay store intelligence events.")
    parser.add_argument("--store-id", default="STORE_BLR_002")
    parser.add_argument("--output", default="data/events.jsonl")
    parser.add_argument("--pos-output", default="data/pos_transactions.csv")
    parser.add_argument("--sessions", type=int, default=32)
    parser.add_argument("--video-dir", help="Directory of CCTV MP4 clips to process with the motion-based baseline.")
    parser.add_argument("--api-url", help="When set, stream generated events into the API.")
    parser.add_argument("--delay", type=float, default=0.0, help="Delay between API batches for simulated live mode.")
    args = parser.parse_args()

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    start = datetime(2026, 3, 3, 10, 0, tzinfo=timezone.utc)
    events = video_events(args.video_dir, args.store_id, start) if args.video_dir else simulated_events(args.store_id, start, sessions=args.sessions)
    count = write_jsonl(events, args.output)
    pos_count = emit_pos(events, args.pos_output)
    print(f"wrote {count} events to {args.output}")
    print(f"wrote {pos_count} POS transactions to {args.pos_output}")
    if args.api_url:
        post_batches(events, args.api_url, args.delay)


if __name__ == "__main__":
    main()
