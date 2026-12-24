from pathlib import Path

import joblib
import numpy as np

from app.train_model import FEATURES


MODEL_PATH = (
    Path(__file__).resolve().parents[1]
    / "artifacts"
    / "isolation_forest.joblib"
)


class Detector:

    def __init__(self):

        bundle = joblib.load(MODEL_PATH)

        if bundle["features"] != FEATURES:
            raise ValueError("Model feature schema mismatch")

        self.models = bundle["models"]
        self.thresholds = bundle["thresholds"]
        self.version = bundle["version"]

    def predict_event(self, event):

        values = [
            float(getattr(event, feature))
            for feature in FEATURES
        ]

        return self.predict(event.service, values)

    def predict(self, service, values):

        matrix = np.asarray([values], dtype=float)

        score = float(
            -self.models[service].score_samples(matrix)[0]
        )

        return {
            "is_anomaly": score >= self.thresholds[service],
            "anomaly_score": score,
            "threshold": self.thresholds[service],
            "model_version": self.version
        }
