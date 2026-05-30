# Choices

## 1. Detection Model

Options considered were YOLOv8 or YOLOv9 with ByteTrack, RT-DETR with a tracker, MediaPipe, and a VLM-assisted approach. AI suggested YOLOv8 as the default because it is mature, well documented, easy to run on commodity hardware, and has a strong ecosystem for people detection and tracking. I agree with that recommendation for the first production pass. The intended real-clip path is YOLOv8 person detection plus ByteTrack-style tracking, then a small re-identification layer that uses trajectory continuity and short re-entry windows before escalating to visual embeddings.

I did not make a VLM required in the core loop. For this problem, VLM latency and cost are hard to justify for every frame. A VLM could still help label zones from sample frames or validate staff-uniform heuristics offline. If used, the prompt would ask the VLM to identify the visible retail zone and whether the person appears to be staff based on uniform cues, while explicitly ignoring faces because footage is anonymised. I would only promote that to production after measuring agreement against manually labelled frames.

The video mode processes MP4 clips conservatively, mapping camera names to roles and using motion intensity as a confidence proxy because real-world footage rarely comes with perfect ground truth during development. It is not presented as a perfect detector; it is a practical bridge that proves the repo can read real footage, emit the required schema, and feed the API while keeping confidence values honest.

## 2. Event Schema

The challenge provides the event schema, so the main decision was how strictly to validate it. AI suggested enforcing UUIDv4 for `event_id`, enum-only event types, bounded confidence, non-negative dwell, and ISO timestamps. I chose to enforce the semantic fields that protect analytics correctness, but not UUID format at the API boundary. The pipeline emits UUIDv4, while the ingest endpoint accepts any non-empty unique ID. This makes the API friendlier to scorer fixtures and manual debugging without weakening idempotency.

The schema stores `is_staff`, confidence, and raw metadata instead of suppressing uncertain detections. That matches the problem statement’s emphasis on confidence calibration: low-confidence events are visible to downstream logic and can be audited later.

## 3. API Architecture

The main API options were streaming aggregates, materialised summary tables, or raw event storage with query-time aggregation. AI initially suggested summary tables for speed. I chose raw event storage with indexed SQLite queries because this challenge values correctness, replayability, and simple setup. Query-time computation also makes edge cases easier to test: empty stores, all-staff clips, zero purchases, re-entry, and duplicate ingestion all flow from the same stored facts.

The architecture can scale later by moving events into PostgreSQL or Kafka and materialising hourly summaries. The public endpoint contracts would stay the same. For the take-home, the simpler design is more robust: `docker compose up` starts one service, tests are deterministic, and every answer can be explained from the event table.
