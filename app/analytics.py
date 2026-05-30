from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import mean
from typing import Iterable

from app.models import Anomaly, FunnelResponse, FunnelStage, HeatmapResponse, HeatmapZone, StoreMetrics
from app.storage import load_events, load_transactions


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def _customer_events(store_id: str):
    return [row for row in load_events(store_id) if not bool(row["is_staff"])]


def _session_sets(events: Iterable) -> dict[str, set[str]]:
    stages: dict[str, set[str]] = {
        "Entry": set(),
        "Zone Visit": set(),
        "Billing Queue": set(),
        "Purchase": set(),
    }
    for row in events:
        visitor = row["visitor_id"]
        event_type = row["event_type"]
        if event_type in {"ENTRY", "REENTRY"}:
            stages["Entry"].add(visitor)
        if event_type in {"ZONE_ENTER", "ZONE_DWELL"} and row["zone_id"]:
            stages["Zone Visit"].add(visitor)
        if event_type == "BILLING_QUEUE_JOIN" or row["zone_id"] == "BILLING":
            stages["Billing Queue"].add(visitor)
    return stages


def _converted_visitors(store_id: str, events: list) -> set[str]:
    txns = load_transactions(store_id)
    billing_events = [
        (row["visitor_id"], parse_ts(row["timestamp"]))
        for row in events
        if row["zone_id"] == "BILLING" or row["event_type"] == "BILLING_QUEUE_JOIN"
    ]
    converted: set[str] = set()
    for txn in txns:
        txn_ts = parse_ts(txn["timestamp"])
        for visitor_id, event_ts in billing_events:
            if timedelta(0) <= txn_ts - event_ts <= timedelta(minutes=5):
                converted.add(visitor_id)
                break
    return converted


def metrics_for_store(store_id: str) -> StoreMetrics:
    events = _customer_events(store_id)
    timestamps = [parse_ts(row["timestamp"]) for row in events]
    unique_visitors = len({row["visitor_id"] for row in events if row["event_type"] in {"ENTRY", "REENTRY"}})
    if unique_visitors == 0:
        unique_visitors = len({row["visitor_id"] for row in events})

    dwell_by_zone: dict[str, list[int]] = defaultdict(list)
    abandons = 0
    joins = 0
    current_queue_depth = 0
    for row in events:
        if row["zone_id"] and row["dwell_ms"] > 0:
            dwell_by_zone[row["zone_id"]].append(row["dwell_ms"])
        if row["event_type"] == "BILLING_QUEUE_JOIN":
            joins += 1
            metadata = json.loads(row["metadata"] or "{}")
            current_queue_depth = max(current_queue_depth, int(metadata.get("queue_depth") or 0))
        if row["event_type"] == "BILLING_QUEUE_ABANDON":
            abandons += 1

    converted = _converted_visitors(store_id, events)
    conversion_rate = round(len(converted) / unique_visitors, 4) if unique_visitors else 0.0
    abandonment_rate = round(abandons / joins, 4) if joins else 0.0

    return StoreMetrics(
        store_id=store_id,
        window_start=min(timestamps) if timestamps else None,
        window_end=max(timestamps) if timestamps else None,
        unique_visitors=unique_visitors,
        purchases=len(converted),
        conversion_rate=conversion_rate,
        avg_dwell_per_zone_ms={zone: round(mean(values), 2) for zone, values in dwell_by_zone.items()},
        current_queue_depth=current_queue_depth,
        abandonment_rate=abandonment_rate,
        data_confidence="LOW" if unique_visitors < 20 else "HIGH",
    )


def funnel_for_store(store_id: str) -> FunnelResponse:
    events = _customer_events(store_id)
    stages = _session_sets(events)
    stages["Purchase"] = _converted_visitors(store_id, events)
    ordered = ["Entry", "Zone Visit", "Billing Queue", "Purchase"]
    response: list[FunnelStage] = []
    previous_count: int | None = None
    for stage in ordered:
        count = len(stages[stage])
        if previous_count is None or previous_count == 0:
            drop_off = 0.0
        else:
            drop_off = round(max(previous_count - count, 0) / previous_count * 100, 2)
        response.append(FunnelStage(stage=stage, count=count, drop_off_pct=drop_off))
        previous_count = count
    return FunnelResponse(store_id=store_id, stages=response)


def heatmap_for_store(store_id: str) -> HeatmapResponse:
    events = _customer_events(store_id)
    entry_sessions = {row["visitor_id"] for row in events if row["event_type"] in {"ENTRY", "REENTRY"}}
    sessions = len(entry_sessions) if entry_sessions else len({row["visitor_id"] for row in events})
    visits: dict[str, set[str]] = defaultdict(set)
    dwell: dict[str, list[int]] = defaultdict(list)
    for row in events:
        zone = row["zone_id"]
        if not zone:
            continue
        if row["event_type"] in {"ZONE_ENTER", "ZONE_DWELL", "BILLING_QUEUE_JOIN"}:
            visits[zone].add(row["visitor_id"])
        if row["dwell_ms"] > 0:
            dwell[zone].append(row["dwell_ms"])
    max_visits = max((len(v) for v in visits.values()), default=0)
    zones: list[HeatmapZone] = []
    for zone_id in sorted(set(visits) | set(dwell)):
        visit_count = len(visits[zone_id])
        avg_dwell = round(mean(dwell[zone_id]), 2) if dwell[zone_id] else 0.0
        score = round((visit_count / max_visits) * 100) if max_visits else 0
        zones.append(
            HeatmapZone(
                zone_id=zone_id,
                visits=visit_count,
                avg_dwell_ms=avg_dwell,
                score=score,
                data_confidence="LOW" if sessions < 20 else "HIGH",
            )
        )
    return HeatmapResponse(store_id=store_id, zones=zones)


def anomalies_for_store(store_id: str) -> list[Anomaly]:
    metrics = metrics_for_store(store_id)
    events = _customer_events(store_id)
    anomalies: list[Anomaly] = []
    if metrics.current_queue_depth >= 8:
        anomalies.append(
            Anomaly(
                type="BILLING_QUEUE_SPIKE",
                severity="CRITICAL",
                message="Billing queue depth is above the critical threshold.",
                suggested_action="Open another billing counter or assign floor staff to checkout support.",
                observed_value=metrics.current_queue_depth,
            )
        )
    elif metrics.current_queue_depth >= 5:
        anomalies.append(
            Anomaly(
                type="BILLING_QUEUE_SPIKE",
                severity="WARN",
                message="Billing queue depth is elevated.",
                suggested_action="Ask the store manager to watch checkout for the next 10 minutes.",
                observed_value=metrics.current_queue_depth,
            )
        )

    if metrics.unique_visitors >= 10 and metrics.conversion_rate < 0.15:
        anomalies.append(
            Anomaly(
                type="CONVERSION_DROP",
                severity="WARN",
                message="Conversion rate is below the operating baseline.",
                suggested_action="Compare staffing and zone dwell against the last seven trading days.",
                observed_value=metrics.conversion_rate,
            )
        )

    if events:
        latest = max(parse_ts(row["timestamp"]) for row in events)
        recent_zones = {row["zone_id"] for row in events if row["zone_id"] and latest - parse_ts(row["timestamp"]) <= timedelta(minutes=30)}
        all_zones = {row["zone_id"] for row in events if row["zone_id"]}
        for zone in sorted(all_zones - recent_zones):
            anomalies.append(
                Anomaly(
                    type="DEAD_ZONE",
                    severity="INFO",
                    message=f"No customer visits detected in {zone} for 30 minutes.",
                    suggested_action="Check camera coverage and merchandising for this zone.",
                    observed_value=0,
                )
            )
    return anomalies
