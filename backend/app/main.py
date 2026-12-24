import json
import os

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from app.database import get_connection

app = FastAPI(
    title="StreamGuard",
    description="Real-time telemetry and ML anomaly detection platform",
    version="1.0.0"
)

origins = os.getenv(
    "FRONTEND_ORIGIN",
    "http://localhost:5175,http://127.0.0.1:5175"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in origins],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"]
)

Service = Literal["checkout", "payments", "catalog"]

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"


@app.get("/")
@app.get("/api/health")
def health():
    with get_connection() as conn:
        conn.execute("SELECT 1")

    return {
        "application": "StreamGuard",
        "version": "1.0.0",
        "status": "UP",
        "database": "CONNECTED"
    }


@app.get("/api/summary")
def summary():
    with get_connection() as conn:
        result = conn.execute("""
            SELECT
                COUNT(*) AS total_events,
                COUNT(anomaly_score) AS scored_events,
                COUNT(*) FILTER (
                    WHERE is_anomaly IS TRUE
                ) AS detected_anomalies,
                COUNT(*) FILTER (
                    WHERE injected_anomaly IS TRUE
                ) AS injected_anomalies,
                COALESCE(AVG(latency_ms), 0) AS average_latency,
                COALESCE(AVG(cpu_percent), 0) AS average_cpu,
                COALESCE(AVG(memory_percent), 0) AS average_memory,
                COUNT(DISTINCT service) AS monitored_services,
                MAX(event_time) AS latest_event_time
            FROM telemetry_events
        """).fetchone()

        services = conn.execute("""
            SELECT
                service,
                COUNT(*) AS total_events,
                COUNT(*) FILTER (
                    WHERE is_anomaly IS TRUE
                ) AS anomalies,
                AVG(latency_ms) AS average_latency,
                AVG(cpu_percent) AS average_cpu,
                AVG(memory_percent) AS average_memory,
                AVG(error_rate_percent) AS average_error_rate
            FROM telemetry_events
            GROUP BY service
            ORDER BY service
        """).fetchall()

    total = result["scored_events"]

    result["anomaly_rate"] = round(
        result["detected_anomalies"] / total * 100, 2
    ) if total else 0

    result["services"] = services
    result["data_source"] = "Simulated telemetry"

    return result


def fetch_events(limit, service, alerts_only=False):
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                event_id,
                event_time,
                service,
                latency_ms,
                cpu_percent,
                memory_percent,
                requests_per_sec,
                error_rate_percent,
                is_anomaly,
                anomaly_score,
                model_version,
                injected_anomaly,
                scenario,
                kafka_partition,
                kafka_offset
            FROM telemetry_events
            WHERE (%s::text IS NULL OR service = %s)
              AND (NOT %s OR is_anomaly IS TRUE)
            ORDER BY event_time DESC, event_id DESC
            LIMIT %s
        """, (
            service,
            service,
            alerts_only,
            limit
        )).fetchall()


@app.get("/api/events")
def events(
    limit: int = Query(50, ge=1, le=500),
    service: Service | None = None
):
    return fetch_events(limit, service)


@app.get("/api/alerts")
def alerts(
    limit: int = Query(50, ge=1, le=500),
    service: Service | None = None
):
    return fetch_events(limit, service, True)


@app.get("/api/model/evaluation")
def model_evaluation():
    with open(
        ARTIFACTS / "evaluation.json",
        encoding="utf-8"
    ) as file:
        return json.load(file)

import asyncio
import logging

from fastapi import WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder


def build_live_snapshot():
    return {
        "type": "telemetry",
        "summary": summary(),
        "events": fetch_events(50, None),
        "alerts": fetch_events(20, None, True)
    }


@app.websocket("/ws/telemetry")
async def telemetry_websocket(websocket: WebSocket):

    origin = websocket.headers.get("origin")

    if origin and origin not in [o.strip() for o in origins]:
        await websocket.close(code=1008)
        return

    await websocket.accept()

    try:
        while True:
            snapshot = await asyncio.to_thread(
                build_live_snapshot
            )

            await websocket.send_json(
                jsonable_encoder(snapshot)
            )

            await asyncio.sleep(3)

    except (WebSocketDisconnect, OSError):
        pass

    except Exception:
        logging.exception("Telemetry stream failed")

        try:
            await websocket.close(code=1011)
        except Exception:
            pass
