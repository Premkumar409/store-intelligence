# Design

## Overview

The system is split into two paths: event production and event intelligence. The detection path owns translating CCTV observations into the required structured event schema. The API path owns validation, idempotent storage, session-level analytics, anomaly detection, health reporting, and the live dashboard.

The API is intentionally event-first. `POST /events/ingest` does not try to compute every aggregate during ingestion. It validates each event, writes it to SQLite with `event_id` as the primary key, and returns partial success for malformed records. Metrics, funnel, heatmap, and anomalies are computed from stored events at request time. This keeps ingestion simple and makes the scoring harness easier to reason about: replaying the same held-out event set cannot inflate counts because duplicate IDs are ignored.

SQLite is the storage engine for the challenge version. For a single take-home container it is the most reliable choice: no extra services, no credentials, no migration server, and fast indexed queries. The schema stores the raw JSON payload alongside queryable columns so the system can answer current endpoints while preserving the original event for audit or future replay.

The analytics layer treats visitor sessions, not raw events, as the business unit. `ENTRY` and `REENTRY` both map to the same visitor_id set, so re-entry does not double count funnel visitors. Staff events are retained in storage for auditability but excluded from customer metrics. POS correlation is time-window based: a visitor in billing within five minutes before a transaction is marked converted.

## Detection Path

The repository includes a deterministic simulator and a real-video baseline. The simulator emits the same schema the model should emit and covers the edge cases named in the problem statement: staff movement, queue buildup, abandonment, re-entry, varied confidence, zone dwell, and quiet periods. The video mode reads MP4 clips with OpenCV, samples frame motion, maps camera names to entry/floor/billing roles, and converts motion segments into schema events. Because real-world footage is ambiguous without manual annotations, the baseline is intentionally conservative and records uncertainty through confidence instead of suppressing ambiguous motion.

For a stronger production version, the next layer would be YOLO-family person detection plus ByteTrack-style tracking, with `pipeline/emit.py` remaining the stable contract between computer vision and the API.

## Live Dashboard

The dashboard is served from `/` by FastAPI and polls the API every three seconds. It is deliberately operational rather than decorative: unique visitors, conversion rate, queue depth, abandonment, heatmap, and anomalies are visible immediately. Running the simulator with `--api-url` proves the detection-output-to-API-to-dashboard loop.

## AI-Assisted Decisions

An LLM helped compare a streaming aggregation design against storing events and computing aggregates on demand. I accepted the on-demand approach for this challenge because correctness, idempotency, and easy testability matter more than sub-millisecond reads.

An LLM suggested rejecting non-UUID event IDs. I overrode that strictness after tests showed short synthetic event IDs are useful in fixtures and scoring harnesses. The production pipeline still emits UUIDv4 IDs, but the API only requires non-empty uniqueness.

An LLM also suggested a separate React dashboard. I chose a server-rendered HTML dashboard instead because `docker compose up` should start everything with no frontend build step. This makes the live proof stronger for reviewers running the repo quickly.
