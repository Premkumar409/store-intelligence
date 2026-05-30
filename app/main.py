from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from starlette.responses import JSONResponse

from app.analytics import anomalies_for_store, funnel_for_store, heatmap_for_store, metrics_for_store
from app.health import health_status
from app.ingestion import ingest_batch
from app.logging_middleware import StructuredLoggingMiddleware
from app.models import IngestRequest
from app.storage import StorageUnavailable, init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Apex Store Intelligence API", version="1.0.0", lifespan=lifespan)
app.add_middleware(StructuredLoggingMiddleware)


@app.exception_handler(StorageUnavailable)
async def storage_exception_handler(_, exc: StorageUnavailable):
    return JSONResponse(
        status_code=503,
        content={"error": "STORAGE_UNAVAILABLE", "message": "The event store is unavailable.", "cause": str(exc)},
    )


@app.post("/events/ingest")
def ingest_events(payload: IngestRequest):
    return ingest_batch(payload)


@app.get("/stores/{store_id}/metrics")
def store_metrics(store_id: str):
    return metrics_for_store(store_id)


@app.get("/stores/{store_id}/funnel")
def store_funnel(store_id: str):
    return funnel_for_store(store_id)


@app.get("/stores/{store_id}/heatmap")
def store_heatmap(store_id: str):
    return heatmap_for_store(store_id)


@app.get("/stores/{store_id}/anomalies")
def store_anomalies(store_id: str):
    return {"store_id": store_id, "anomalies": anomalies_for_store(store_id)}


@app.get("/health")
def health():
    return health_status()


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
    <!doctype html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Apex Store Intelligence</title>
      <style>
        :root { color-scheme: light; font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
        body { margin: 0; background: #f6f7f9; color: #17202a; }
        header { display: flex; justify-content: space-between; gap: 16px; align-items: center; padding: 20px 28px; background: #ffffff; border-bottom: 1px solid #d8dee7; }
        h1 { font-size: 22px; margin: 0; letter-spacing: 0; }
        main { padding: 24px; max-width: 1120px; margin: 0 auto; }
        .toolbar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-bottom: 18px; }
        input, button { height: 38px; border: 1px solid #b9c2cf; border-radius: 6px; background: #fff; padding: 0 12px; font: inherit; }
        button { cursor: pointer; background: #1f6feb; color: white; border-color: #1f6feb; }
        .grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
        .card { background: #fff; border: 1px solid #d8dee7; border-radius: 8px; padding: 16px; min-height: 96px; }
        .label { color: #627084; font-size: 13px; }
        .value { font-size: 30px; font-weight: 700; margin-top: 8px; }
        .wide { grid-column: span 2; }
        .zones { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin-top: 10px; }
        .zone { border-radius: 6px; padding: 12px; color: #111827; background: #e8eef6; border: 1px solid #cfd7e3; }
        .status { font-size: 13px; color: #627084; }
        @media (max-width: 860px) { .grid { grid-template-columns: 1fr 1fr; } .wide { grid-column: span 2; } .zones { grid-template-columns: 1fr; } }
        @media (max-width: 560px) { header, main { padding-left: 16px; padding-right: 16px; } .grid { grid-template-columns: 1fr; } .wide { grid-column: span 1; } }
      </style>
    </head>
    <body>
      <header>
        <h1>Apex Store Intelligence</h1>
        <div class="status" id="status">waiting for live events</div>
      </header>
      <main>
        <div class="toolbar">
          <input id="store" value="STORE_BLR_002" aria-label="Store ID">
          <button onclick="refresh()">Refresh</button>
        </div>
        <section class="grid">
          <div class="card"><div class="label">Unique visitors</div><div class="value" id="visitors">0</div></div>
          <div class="card"><div class="label">Conversion rate</div><div class="value" id="conversion">0%</div></div>
          <div class="card"><div class="label">Queue depth</div><div class="value" id="queue">0</div></div>
          <div class="card"><div class="label">Abandonment</div><div class="value" id="abandonment">0%</div></div>
          <div class="card wide"><div class="label">Heatmap</div><div class="zones" id="zones"></div></div>
          <div class="card wide"><div class="label">Anomalies</div><div id="anomalies" style="margin-top:10px"></div></div>
        </section>
      </main>
      <script>
        async function json(path) { const res = await fetch(path); if (!res.ok) throw new Error(path); return res.json(); }
        async function refresh() {
          const store = document.getElementById('store').value.trim();
          const [metrics, heatmap, anomalies] = await Promise.all([
            json(`/stores/${store}/metrics`), json(`/stores/${store}/heatmap`), json(`/stores/${store}/anomalies`)
          ]);
          document.getElementById('visitors').textContent = metrics.unique_visitors;
          document.getElementById('conversion').textContent = `${Math.round(metrics.conversion_rate * 100)}%`;
          document.getElementById('queue').textContent = metrics.current_queue_depth;
          document.getElementById('abandonment').textContent = `${Math.round(metrics.abandonment_rate * 100)}%`;
          document.getElementById('zones').innerHTML = heatmap.zones.map(z => `<div class="zone" style="background: color-mix(in srgb, #19a974 ${z.score}%, #eef2f7)"><strong>${z.zone_id}</strong><br>${z.visits} visits · ${Math.round(z.avg_dwell_ms / 1000)}s avg</div>`).join('') || '<span class="status">No zone visits yet</span>';
          document.getElementById('anomalies').innerHTML = anomalies.anomalies.map(a => `<p><strong>${a.severity}</strong> ${a.type}<br><span class="status">${a.suggested_action}</span></p>`).join('') || '<span class="status">No active anomalies</span>';
          document.getElementById('status').textContent = `updated ${new Date().toLocaleTimeString()}`;
        }
        refresh();
        setInterval(refresh, 3000);
      </script>
    </body>
    </html>
    """
