from __future__ import annotations

import json
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        trace_id = request.headers.get("x-trace-id", str(uuid.uuid4()))
        started = time.perf_counter()
        status_code = 500
        response = None
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            store_id = request.path_params.get("store_id") or request.path_params.get("id")
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            event_count = request.headers.get("x-event-count")
            print(
                json.dumps(
                    {
                        "trace_id": trace_id,
                        "store_id": store_id,
                        "endpoint": request.url.path,
                        "latency_ms": latency_ms,
                        "event_count": int(event_count) if event_count and event_count.isdigit() else None,
                        "status_code": status_code,
                    },
                    sort_keys=True,
                ),
                flush=True,
            )
            if response is not None:
                response.headers["x-trace-id"] = trace_id
