from __future__ import annotations

import csv

from app.storage import init_db, upsert_transaction


def load_pos_csv(path: str) -> int:
    init_db()
    count = 0
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            upsert_transaction(
                store_id=row["store_id"],
                transaction_id=row["transaction_id"],
                timestamp=row["timestamp"],
                basket_value_inr=float(row["basket_value_inr"]),
            )
            count += 1
    return count
