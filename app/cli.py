from __future__ import annotations

import argparse
import json

from app.ingestion import ingest_batch
from app.models import IngestRequest
from app.pos import load_pos_csv
from app.storage import init_db


def ingest_jsonl(path: str, batch_size: int = 500) -> int:
    init_db()
    total = 0
    batch: list[dict] = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            batch.append(json.loads(line))
            if len(batch) == batch_size:
                total += ingest_batch(IngestRequest(events=batch)).accepted
                batch = []
    if batch:
        total += ingest_batch(IngestRequest(events=batch)).accepted
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Store Intelligence utility commands")
    sub = parser.add_subparsers(dest="command", required=True)
    jsonl = sub.add_parser("ingest-jsonl")
    jsonl.add_argument("path")
    pos = sub.add_parser("load-pos")
    pos.add_argument("path")
    args = parser.parse_args()
    if args.command == "ingest-jsonl":
        print(f"stored {ingest_jsonl(args.path)} events")
    elif args.command == "load-pos":
        print(f"stored {load_pos_csv(args.path)} transactions")


if __name__ == "__main__":
    main()
