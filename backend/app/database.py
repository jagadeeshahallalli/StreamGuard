import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def get_connection():

    database_url = os.getenv("DATABASE_URL")

    if database_url:
        return psycopg.connect(
            database_url,
            connect_timeout=10,
            row_factory=dict_row
        )

    return psycopg.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "5433")),
        dbname=os.getenv("DB_NAME", "streamguard_db"),
        user=os.getenv("DB_USER", "streamguard"),
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
        row_factory=dict_row
    )


def initialize_database():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS telemetry_events (
                event_id UUID PRIMARY KEY,
                event_time TIMESTAMPTZ NOT NULL,
                ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

                service VARCHAR(30) NOT NULL,
                latency_ms DOUBLE PRECISION NOT NULL,
                cpu_percent DOUBLE PRECISION NOT NULL,
                memory_percent DOUBLE PRECISION NOT NULL,
                requests_per_sec DOUBLE PRECISION NOT NULL,
                error_rate_percent DOUBLE PRECISION NOT NULL,

                injected_anomaly BOOLEAN NOT NULL,
                scenario VARCHAR(40) NOT NULL,
                source VARCHAR(30) NOT NULL,

                kafka_partition INTEGER NOT NULL,
                kafka_offset BIGINT NOT NULL,

                is_anomaly BOOLEAN,
                anomaly_score DOUBLE PRECISION,
                model_version VARCHAR(100),

                CHECK (latency_ms >= 0),
                CHECK (cpu_percent BETWEEN 0 AND 100),
                CHECK (memory_percent BETWEEN 0 AND 100),
                CHECK (requests_per_sec >= 0),
                CHECK (error_rate_percent BETWEEN 0 AND 100)
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_telemetry_time
            ON telemetry_events (event_time DESC)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_telemetry_service_time
            ON telemetry_events (service, event_time DESC)
        """)

    print("Database initialized successfully")


if __name__ == "__main__":
    initialize_database()

    with get_connection() as conn:
        result = conn.execute(
            "SELECT COUNT(*) AS total_events FROM telemetry_events"
        ).fetchone()

        print("Stored events:", result["total_events"])
