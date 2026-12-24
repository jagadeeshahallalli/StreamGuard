import json
import random
from pathlib import Path

import joblib
import numpy as np

from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    roc_auc_score
)

from app.events import generate_event, BASELINES


FEATURES = [
    "latency_ms",
    "cpu_percent",
    "memory_percent",
    "requests_per_sec",
    "error_rate_percent"
]

MODEL_VERSION = "isolation-forest-v1"

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"


def feature_vector(event):
    return [
        float(getattr(event, name))
        for name in FEATURES
    ]


def make_dataset(service, count, anomaly_rate, seed):

    rng = random.Random(seed)

    events = [
        generate_event(rng, anomaly_rate, service)
        for _ in range(count)
    ]

    x = np.asarray([
        feature_vector(event)
        for event in events
    ])

    y = np.asarray([
        int(event.injected_anomaly)
        for event in events
    ])

    return x, y


def calculate_metrics(actual, predicted, scores):

    tn, fp, fn, tp = confusion_matrix(
        actual,
        predicted,
        labels=[0, 1]
    ).ravel()

    return {
        "precision": round(float(
            precision_score(actual, predicted, zero_division=0)
        ), 4),

        "recall": round(float(
            recall_score(actual, predicted, zero_division=0)
        ), 4),

        "f1_score": round(float(
            f1_score(actual, predicted, zero_division=0)
        ), 4),

        "roc_auc": round(float(
            roc_auc_score(actual, scores)
        ), 4),

        "false_positive_rate": round(
            float(fp / (fp + tn)) if fp + tn else 0, 4
        ),

        "true_positives": int(tp),
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn)
    }


def train():

    models = {}
    thresholds = {}
    results = {}

    all_actual = []
    all_predicted = []
    all_scores = []

    for index, service in enumerate(BASELINES):

        x_train, _ = make_dataset(
            service, 600, 0.0, 1000 + index
        )

        x_calibration, _ = make_dataset(
            service, 200, 0.0, 2000 + index
        )

        x_test, y_test = make_dataset(
            service, 400, 0.15, 3000 + index
        )

        model = IsolationForest(
            n_estimators=100,
            max_samples=256,
            contamination="auto",
            random_state=42,
            n_jobs=1
        )

        model.fit(x_train)

        calibration_scores = -model.score_samples(
            x_calibration
        )

        threshold = float(
            np.quantile(calibration_scores, 0.95)
        )

        scores = -model.score_samples(x_test)

        predicted = (scores >= threshold).astype(int)

        models[service] = model
        thresholds[service] = threshold

        results[service] = {
            "threshold": round(threshold, 4),
            **calculate_metrics(
                y_test, predicted, scores
            )
        }

        all_actual.extend(y_test.tolist())
        all_predicted.extend(predicted.tolist())
        all_scores.extend((scores - threshold).tolist())

    report = {
        "model_version": MODEL_VERSION,
        "dataset_type": "synthetic_simulated_telemetry",
        "training_records": 1800,
        "calibration_records": 600,
        "test_records": 1200,
        "features": FEATURES,
        "services": results,
        "overall": calculate_metrics(
            all_actual,
            all_predicted,
            all_scores
        )
    }

    ARTIFACTS.mkdir(exist_ok=True)

    joblib.dump({
        "version": MODEL_VERSION,
        "features": FEATURES,
        "models": models,
        "thresholds": thresholds
    }, ARTIFACTS / "isolation_forest.joblib")

    (ARTIFACTS / "evaluation.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("\nModel training completed successfully!")


if __name__ == "__main__":
    train()
