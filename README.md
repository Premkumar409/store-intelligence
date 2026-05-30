# Store Intelligence Platform

End-to-end Store Intelligence system built for the Apex Retail Engineering Challenge.

The platform transforms raw CCTV footage into real-time retail analytics by combining computer vision, event streaming, visitor session tracking, anomaly detection, and a production-ready REST API.

---

# Architecture

```text
CCTV Footage
     │
     ▼
Detection Pipeline
(OpenCV + Tracking)
     │
     ▼
Structured Events
(JSONL/Event Stream)
     │
     ▼
FastAPI Intelligence API
     │
     ├── Metrics Engine
     ├── Funnel Analytics
     ├── Heatmap Analytics
     ├── Anomaly Detection
     └── Health Monitoring
     │
     ▼
Live Dashboard
```

---

# Features

## Detection Pipeline

* Person detection and tracking
* Entry / Exit detection
* Visitor session generation
* Zone visit tracking
* Dwell time calculation
* Billing queue detection
* Re-entry detection
* Staff exclusion support
* Confidence scoring

## Intelligence API

### Event Ingestion

```http
POST /events/ingest
```

* Accepts batches up to 500 events
* Idempotent ingestion
* Event validation
* Duplicate detection
* Partial success handling

### Metrics

```http
GET /stores/{store_id}/metrics
```

Returns:

* Unique Visitors
* Conversion Rate
* Average Dwell Time
* Queue Depth
* Abandonment Rate
* Data Confidence

### Funnel Analytics

```http
GET /stores/{store_id}/funnel
```

Tracks:

```text
Entry
  ↓
Zone Visit
  ↓
Billing Queue
  ↓
Purchase
```

Includes:

* Stage counts
* Drop-off percentages
* Session deduplication
* Re-entry handling

### Heatmap Analytics

```http
GET /stores/{store_id}/heatmap
```

Returns:

* Zone frequency
* Average dwell
* Normalized heat score (0-100)

### Anomaly Detection

```http
GET /stores/{store_id}/anomalies
```

Detects:

* Queue spikes
* Conversion drops
* Dead zones
* Stale activity

### Health Monitoring

```http
GET /health
```

Returns:

* Service status
* Last event timestamp
* Feed freshness
* STALE_FEED warnings

---

# Project Structure

```text
store-intelligence/
│
├── app/
│   ├── main.py
│   ├── analytics.py
│   ├── ingestion.py
│   ├── health.py
│   ├── storage.py
│   └── models.py
│
├── pipeline/
│   ├── detect.py
│   ├── tracker.py
│   ├── emit.py
│   └── run.sh
│
├── docs/
│   ├── DESIGN.md
│   └── CHOICES.md
│
├── tests/
│
├── docker-compose.yml
├── Dockerfile
└── README.md
```

---

# Quick Start

## 1. Clone Repository

```bash
git clone <repository-url>
cd store-intelligence
```

## 2. Start Services

```bash
docker compose up --build
```

API:

```text
http://localhost:8000
```

Dashboard:

```text
http://localhost:8000/
```

---

# Generate Sample Events

```bash
docker compose exec api \
python -m pipeline.detect \
--output data/events.jsonl \
--pos-output data/pos_transactions.csv
```

---

# Load Events

```bash
docker compose exec api \
python -m app.cli ingest-jsonl \
data/events.jsonl
```

Load POS data:

```bash
docker compose exec api \
python -m app.cli load-pos \
data/pos_transactions.csv
```

---

# Simulate Real-Time Streaming

```bash
docker compose exec api \
python -m pipeline.detect \
--api-url http://127.0.0.1:8000 \
--delay 1
```

Events will stream into the API and update metrics live.

---

# CCTV Processing Mode

Place challenge videos in:

```text
CCTV Footage/
```

Run:

```bash
docker compose exec api \
python -m pipeline.detect \
--video-dir "/srv/store-intelligence/CCTV Footage" \
--output data/cctv_events.jsonl \
--pos-output data/cctv_pos_transactions.csv
```

Then:

```bash
docker compose exec api \
python -m app.cli ingest-jsonl data/cctv_events.jsonl

docker compose exec api \
python -m app.cli load-pos data/cctv_pos_transactions.csv
```

---

# Testing

Run all tests:

```bash
pytest
```

Coverage:

```bash
pytest \
--cov=app \
--cov=pipeline \
--cov-report=term-missing
```

Current coverage:

```text
81%+
```

---

# Production Readiness

Implemented:

* Dockerized deployment
* Structured JSON logging
* Request tracing
* Idempotent event ingestion
* Graceful error handling
* Health monitoring
* Database persistence
* Test coverage >70%

Every request logs:

```json
{
  "trace_id": "...",
  "store_id": "...",
  "endpoint": "...",
  "latency_ms": 12,
  "event_count": 100,
  "status_code": 200
}
```

---

# AI-Assisted Development

AI tools were used throughout development for:

* Architecture exploration
* Detection model evaluation
* Event schema design
* Test generation
* API implementation reviews

All major AI-assisted decisions, trade-offs, overrides, and reasoning are documented in:

```text
docs/DESIGN.md
docs/CHOICES.md
```

---

# North Star Metric

```text
Offline Store Conversion Rate
=
Visitors Who Purchased
÷
Unique Visitors
```

Every component in this system is designed to improve the accuracy and usefulness of this metric.
