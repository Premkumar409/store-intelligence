from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.models import StoreEvent


DEFAULT_DB_PATH = Path(os.getenv("STORE_INTEL_DB", "data/store_intel.sqlite3"))


class StorageUnavailable(RuntimeError):
    pass


def db_path() -> Path:
    return Path(os.getenv("STORE_INTEL_DB", str(DEFAULT_DB_PATH)))


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = db_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        yield conn
        conn.commit()
    except sqlite3.Error as exc:
        raise StorageUnavailable(str(exc)) from exc
    finally:
        try:
            conn.close()  # type: ignore[name-defined]
        except Exception:
            pass


def init_db() -> None:
    with connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
              event_id TEXT PRIMARY KEY,
              store_id TEXT NOT NULL,
              camera_id TEXT NOT NULL,
              visitor_id TEXT NOT NULL,
              event_type TEXT NOT NULL,
              timestamp TEXT NOT NULL,
              zone_id TEXT,
              dwell_ms INTEGER NOT NULL,
              is_staff INTEGER NOT NULL,
              confidence REAL NOT NULL,
              metadata TEXT NOT NULL,
              raw_json TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_events_store_ts ON events(store_id, timestamp)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_events_store_visitor ON events(store_id, visitor_id)")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pos_transactions (
              transaction_id TEXT PRIMARY KEY,
              store_id TEXT NOT NULL,
              timestamp TEXT NOT NULL,
              basket_value_inr REAL NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_pos_store_ts ON pos_transactions(store_id, timestamp)")


def insert_event(conn: sqlite3.Connection, event: StoreEvent) -> bool:
    payload = event.model_dump(mode="json")
    cur = conn.execute(
        """
        INSERT OR IGNORE INTO events (
          event_id, store_id, camera_id, visitor_id, event_type, timestamp, zone_id,
          dwell_ms, is_staff, confidence, metadata, raw_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event.event_id,
            event.store_id,
            event.camera_id,
            event.visitor_id,
            event.event_type.value,
            event.timestamp.isoformat().replace("+00:00", "Z"),
            event.zone_id,
            event.dwell_ms,
            int(event.is_staff),
            event.confidence,
            json.dumps(payload["metadata"], sort_keys=True),
            json.dumps(payload, sort_keys=True),
        ),
    )
    return cur.rowcount == 1


def load_events(store_id: str | None = None) -> list[sqlite3.Row]:
    query = "SELECT * FROM events"
    params: tuple[str, ...] = ()
    if store_id:
        query += " WHERE store_id = ?"
        params = (store_id,)
    query += " ORDER BY timestamp ASC"
    with connect() as conn:
        return list(conn.execute(query, params))


def load_transactions(store_id: str | None = None) -> list[sqlite3.Row]:
    query = "SELECT * FROM pos_transactions"
    params: tuple[str, ...] = ()
    if store_id:
        query += " WHERE store_id = ?"
        params = (store_id,)
    query += " ORDER BY timestamp ASC"
    with connect() as conn:
        return list(conn.execute(query, params))


def upsert_transaction(store_id: str, transaction_id: str, timestamp: str, basket_value_inr: float) -> None:
    with connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO pos_transactions(transaction_id, store_id, timestamp, basket_value_inr)
            VALUES (?, ?, ?, ?)
            """,
            (transaction_id, store_id, timestamp, basket_value_inr),
        )
