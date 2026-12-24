import math
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from pydantic import ValidationError
from fastapi.testclient import TestClient

from app.events import TelemetryEvent
from app.detector import Detector
from app.main import app

client = TestClient(app)


def valid_payload():
    return {
        "event_id": str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": "checkout",
        "latency_ms": 130,
        "cpu_percent": 38,
        "memory_percent": 48,
        "requests_per_sec": 90,
        "error_rate_percent": 0.4,
        "injected_anomaly": False,
        "scenario": "normal",
        "source": "simulator"
    }


def test_valid_telemetry():
    event = TelemetryEvent.model_validate(valid_payload())
    assert event.service == "checkout"


@pytest.mark.parametrize("field,value", [
    ("latency_ms", -10),
    ("cpu_percent", 150),
    ("memory_percent", -5),
    ("service", "unknown")
])
def test_invalid_telemetry(field, value):
    payload = valid_payload()
    payload[field] = value

    with pytest.raises(ValidationError):
        TelemetryEvent.model_validate(payload)


def test_anomaly_detector():
    detector = Detector()
    event = TelemetryEvent.model_validate(valid_payload())
    result = detector.predict_event(event)

    assert math.isfinite(result["anomaly_score"])
    assert math.isfinite(result["threshold"])

    assert bool(result["is_anomaly"]) == (
        result["anomaly_score"] >= result["threshold"]
    )

    assert result["model_version"] == "isolation-forest-v1"


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "UP"


def test_summary():
    response = client.get("/api/summary")
    assert response.status_code == 200

    data = response.json()

    assert data["total_events"] >= data["scored_events"]
    assert data["scored_events"] >= data["detected_anomalies"]
    assert 0 <= data["anomaly_rate"] <= 100


def test_events():
    response = client.get("/api/events?limit=5")
    assert response.status_code == 200
    assert len(response.json()) <= 5


def test_service_filter():
    response = client.get("/api/events?service=checkout")
    assert response.status_code == 200

    assert all(
        event["service"] == "checkout"
        for event in response.json()
    )


def test_invalid_limit():
    response = client.get("/api/events?limit=0")
    assert response.status_code == 422


def test_alerts():
    response = client.get("/api/alerts")
    assert response.status_code == 200

    assert all(
        event["is_anomaly"] is True
        for event in response.json()
    )


def test_model_evaluation():
    response = client.get("/api/model/evaluation")
    assert response.status_code == 200

    data = response.json()

    assert data["test_records"] > 0

    for metric in ["precision", "recall", "f1_score", "roc_auc"]:
        assert 0 <= data["overall"][metric] <= 1
