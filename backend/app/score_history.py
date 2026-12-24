from app.database import get_connection
from app.detector import Detector
from app.train_model import FEATURES


def main():

    detector = Detector()
    processed = 0
    detected = 0

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT *
            FROM telemetry_events
            WHERE is_anomaly IS NULL
            ORDER BY event_time
        """).fetchall()

        for row in rows:

            result = detector.predict(
                row["service"],
                [row[feature] for feature in FEATURES]
            )

            conn.execute("""
                UPDATE telemetry_events
                SET is_anomaly = %s,
                    anomaly_score = %s,
                    model_version = %s
                WHERE event_id = %s
            """, (
                result["is_anomaly"],
                result["anomaly_score"],
                result["model_version"],
                row["event_id"]
            ))

            processed += 1
            detected += int(result["is_anomaly"])

    print("Events scored:", processed)
    print("Anomalies detected:", detected)
    print("Model version:", detector.version)


if __name__ == "__main__":
    main()
