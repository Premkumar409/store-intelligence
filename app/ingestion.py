from __future__ import annotations

from pydantic import ValidationError

from app.models import IngestAccepted, IngestRejected, IngestRequest, IngestResponse, StoreEvent
from app.storage import connect, insert_event


def ingest_batch(payload: IngestRequest) -> IngestResponse:
    results: list[IngestAccepted] = []
    errors: list[IngestRejected] = []
    duplicates = 0

    with connect() as conn:
        for index, raw in enumerate(payload.events):
            try:
                event = StoreEvent.model_validate(raw)
            except ValidationError as exc:
                event_id = raw.get("event_id") if isinstance(raw, dict) else None
                errors.append(
                    IngestRejected(
                        index=index,
                        event_id=event_id,
                        errors=[f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in exc.errors()],
                    )
                )
                continue

            inserted = insert_event(conn, event)
            if inserted:
                results.append(IngestAccepted(event_id=event.event_id, status="stored"))
            else:
                duplicates += 1
                results.append(IngestAccepted(event_id=event.event_id, status="duplicate"))

    return IngestResponse(
        accepted=sum(1 for item in results if item.status == "stored"),
        duplicates=duplicates,
        rejected=len(errors),
        results=results,
        errors=errors,
    )
