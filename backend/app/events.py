from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4
import random

from pydantic import BaseModel, Field, AwareDatetime, ConfigDict


class TelemetryEvent(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False
    )

    event_id: UUID
    timestamp: AwareDatetime
    service: Literal["checkout", "payments", "catalog"]

    latency_ms: float = Field(ge=0, le=60000)
    cpu_percent: float = Field(ge=0, le=100)
    memory_percent: float = Field(ge=0, le=100)
    requests_per_sec: float = Field(ge=0, le=100000)
    error_rate_percent: float = Field(ge=0, le=100)

    injected_anomaly: bool
    scenario: str = Field(max_length=40)
    source: Literal["simulator"] = "simulator"


BASELINES = {
    "checkout": (130, 38, 48, 90, 0.4),
    "payments": (180, 44, 55, 65, 0.6),
    "catalog": (85, 28, 40, 140, 0.3)
}


def generate_event(rng, anomaly_rate=0.10, service=None):

    service = service or rng.choice(list(BASELINES))

    l, c, m, r, e = BASELINES[service]

    latency = rng.gauss(l, 18)
    cpu = rng.gauss(c, 7)
    memory = rng.gauss(m, 5)
    requests = rng.gauss(r, 15)
    errors = rng.gauss(e, 0.2)

    anomaly = rng.random() < anomaly_rate
    scenario = "normal"

    if anomaly:
        scenario = rng.choice([
            "latency_spike",
            "resource_pressure",
            "error_burst",
            "traffic_surge"
        ])

        if scenario == "latency_spike":
            latency *= rng.uniform(4, 8)

        elif scenario == "resource_pressure":
            cpu = rng.uniform(85, 99)
            memory = rng.uniform(85, 98)
            latency *= 2.5

        elif scenario == "error_burst":
            errors = rng.uniform(12, 35)

        elif scenario == "traffic_surge":
            requests *= rng.uniform(4, 7)
            cpu += 30

    return TelemetryEvent(
        event_id=uuid4(),
        timestamp=datetime.now(timezone.utc),
        service=service,
        latency_ms=round(max(0, latency), 2),
        cpu_percent=round(min(100, max(0, cpu)), 2),
        memory_percent=round(min(100, max(0, memory)), 2),
        requests_per_sec=round(max(0, requests), 2),
        error_rate_percent=round(min(100, max(0, errors)), 2),
        injected_anomaly=anomaly,
        scenario=scenario
    )
