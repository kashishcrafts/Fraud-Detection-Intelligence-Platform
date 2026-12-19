"""Smoke test for the trained Random Forest model.

Run from the repository root:  python predict.py
"""

from pathlib import Path

import joblib

MODEL_PATH = Path(__file__).resolve().parent / "models" / "random_forest.pkl"


def main() -> None:
    model = joblib.load(MODEL_PATH)
    print(f"Model class: {type(model).__name__}")
    print(f"Input features expected: {model.n_features_in_}")

    sample = [[0] * model.n_features_in_]
    prediction = model.predict(sample)
    print(f"Prediction on a zero feature vector: {int(prediction[0])}")


if __name__ == "__main__":
    main()
