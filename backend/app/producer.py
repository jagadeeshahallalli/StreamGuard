import argparse
import os
import random
import time

from confluent_kafka import Producer
from app.events import generate_event


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--interval", type=float, default=0.2)
    parser.add_argument("--anomaly-rate", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=42)

    args = parser.parse_args()

    if args.count < 0 or args.interval < 0:
        parser.error("Count and interval must be non-negative")

    if not 0 <= args.anomaly_rate <= 1:
        parser.error("Anomaly rate must be between 0 and 1")

    producer = Producer({
        "bootstrap.servers": os.getenv(
            "KAFKA_BOOTSTRAP_SERVERS",
            "127.0.0.1:29092"
        ),
        "broker.address.family": "v4",
        "client.id": "streamguard-producer",
        "enable.idempotence": True,
        "acks": "all",
        "delivery.timeout.ms": 10000
    })

    rng = random.Random(args.seed)

    sent = 0
    delivered = 0
    failed = 0
    anomalies = 0

    def on_delivery(error, message):
        nonlocal delivered, failed

        if error:
            failed += 1
            print("Delivery failed:", error)
        else:
            delivered += 1

    print("StreamGuard Producer Started")

    try:
        while args.count == 0 or sent < args.count:

            event = generate_event(rng, args.anomaly_rate)

            producer.produce(
                "streamguard.events",
                key=event.service.encode("utf-8"),
                partition={"catalog": 0, "checkout": 1, "payments": 2}[event.service],
                value=event.model_dump_json().encode("utf-8"),
                callback=on_delivery
            )

            sent += 1
            anomalies += int(event.injected_anomaly)

            print(
                f"{sent:04d} | {event.service:10} | "
                f"Latency: {event.latency_ms:7.2f} ms | "
                f"{event.scenario}"
            )

            producer.poll(0)
            time.sleep(args.interval)

    except KeyboardInterrupt:
        print("Stopping producer...")

    finally:
        remaining = producer.flush(15)

    print("\n===== PRODUCER SUMMARY =====")
    print("Events sent:", sent)
    print("Events delivered:", delivered)
    print("Injected anomalies:", anomalies)
    print("Failed deliveries:", failed)
    print("Undelivered events:", remaining)

    if failed or remaining:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
