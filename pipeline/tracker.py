from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class Track:
    visitor_id: str
    last_seen: datetime
    exited_at: datetime | None = None
    is_staff: bool = False


class SessionTracker:
    """Small Re-ID layer for simulator and fallback video processing."""

    def __init__(self, reentry_window_seconds: int = 180):
        self.reentry_window = timedelta(seconds=reentry_window_seconds)
        self.tracks: dict[str, Track] = {}

    def assign(self, raw_track_id: str, seen_at: datetime, is_staff: bool = False) -> tuple[str, bool]:
        existing = self.tracks.get(raw_track_id)
        if existing and existing.exited_at and seen_at - existing.exited_at <= self.reentry_window:
            existing.last_seen = seen_at
            existing.exited_at = None
            return existing.visitor_id, True
        if existing:
            existing.last_seen = seen_at
            return existing.visitor_id, False
        visitor_id = f"VIS_{raw_track_id}"
        self.tracks[raw_track_id] = Track(visitor_id=visitor_id, last_seen=seen_at, is_staff=is_staff)
        return visitor_id, False

    def mark_exit(self, raw_track_id: str, exited_at: datetime) -> None:
        if raw_track_id in self.tracks:
            self.tracks[raw_track_id].exited_at = exited_at
