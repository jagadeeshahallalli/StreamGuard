import argparse
import hashlib
import json
import os
import time

from confluent_kafka import Consumer, Producer, KafkaException
from pydantic import ValidationError

from app.database import get_connection
from app.events import TelemetryEvent


BOOTSTRAP = os.getenv(
    "KAFKA_BOOTSTRAP_SERVERS",
    "127.0.0.1:29092"
)


def _insert_event(conn, event, message):

    with conn.transaction():

        result = conn.execute("""
            INSERT INTO telemetry_events (
                event_id,
                event_time,
                service,
                latency_ms,
                cpu_percent,
                memory_percent,
                requests_per_sec,
                error_rate_percent,
                injected_anomaly,
                scenario,
                source,
                kafka_partition,
                kafka_offset
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (event_id) DO NOTHING
        """, (
            event.event_id,
            event.timestamp,
            event.service,
            event.latency_ms,
            event.cpu_percent,
            event.memory_percent,
            event.requests_per_sec,
            event.error_rate_percent,
            event.injected_anomaly,
            event.scenario,
            event.source,
            message.partition(),
            message.offset()
        ))

        inserted = result.rowcount == 1

    return inserted



from functools import lru_cache
from app.detector import Detector


@lru_cache(maxsize=1)
def get_detector():
    return Detector()


def save_event(conn, event, message):
    with conn.transaction():
        inserted = _insert_event(conn, event, message)

        if inserted:
            prediction = get_detector().predict_event(event)

            result = conn.execute(
                """
                UPDATE telemetry_events
                SET is_anomaly = %s,
                    anomaly_score = %s,
                    model_version = %s
                WHERE event_id = %s
                """,
                (
                    prediction["is_anomaly"],
                    prediction["anomaly_score"],
                    prediction["model_version"],
                    event.event_id
                )
            )

            if result.rowcount != 1:
                raise RuntimeError("Event scoring update failed")

    return inserted


def send_dead_letter(producer, message, error):

    raw = message.value() or b""

    record = {
        "topic": message.topic(),
        "partition": message.partition(),
        "offset": message.offset(),
        "payload_sha256": hashlib.sha256(raw).hexdigest(),
        "payload_bytes": len(raw),
        "validation_error_count": error.error_count()
    }

    delivery_errors = []

    def callback(err, msg):
        if err:
            delivery_errors.append(str(err))

    producer.produce(
        "streamguard.dead-letter",
        value=json.dumps(record).encode("utf-8"),
        callback=callback
    )

    remaining = producer.flush(15)

    if remaining or delivery_errors:
        raise RuntimeError("Dead-letter delivery failed")


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--max-events", type=int, default=30)
    parser.add_argument("--idle-timeout", type=float, default=20)
    parser.add_argument("--group", default="streamguard-processor-v1")

    args = parser.parse_args()

    if args.max_events < 0 or args.idle_timeout < 0:
        parser.error("Limits must be non-negative")

    consumer = Consumer({
        "bootstrap.servers": BOOTSTRAP,
        "broker.address.family": "v4",
        "group.id": args.group,
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
        "enable.auto.offset.store": False
    })

    dlq = Producer({
        "bootstrap.servers": BOOTSTRAP,
        "broker.address.family": "v4",
        "enable.idempotence": True,
        "acks": "all",
        "delivery.timeout.ms": 10000
    })

    consumer.subscribe(["streamguard.events"])

    processed = 0
    stored = 0
    duplicates = 0
    invalid = 0

    last_activity = time.monotonic()

    print("StreamGuard Consumer Started")

    try:
        with get_connection() as conn:

            while args.max_events == 0 or processed < args.max_events:

                message = consumer.poll(1.0)

                if message is None:
                    if (
                        args.idle_timeout > 0 and
                        time.monotonic() - last_activity >= args.idle_timeout
                    ):
                        break

                    continue

                if message.error():
                    raise KafkaException(message.error())

                last_activity = time.monotonic()

                try:
                    event = TelemetryEvent.model_validate_json(
                        message.value() or b""
                    )

                except ValidationError as error:
                    send_dead_letter(dlq, message, error)
                    invalid += 1

                else:
                    if save_event(conn, event, message):
                        stored += 1
                    else:
                        duplicates += 1

                    print(
                        f"{event.service:10} | "
                        f"Partition: {message.partition()} | "
                        f"Offset: {message.offset()}"
                    )

                offsets = consumer.commit(
                    message=message,
                    asynchronous=False
                )

                if offsets and any(p.error for p in offsets):
                    raise RuntimeError("Kafka offset commit failed")

                processed += 1

    except KeyboardInterrupt:
        print("Stopping consumer...")

    finally:
        consumer.close()

    print("\n===== CONSUMER SUMMARY =====")
    print("Processed:", processed)
    print("Stored:", stored)
    print("Duplicates skipped:", duplicates)
    print("Invalid events:", invalid)


if __name__ == "__main__":
    main()
