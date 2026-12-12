"""Train, evaluate and save the phishing detection model.

Run from the repository root:
    .venv\\Scripts\\python -m model.train
"""

import json
from datetime import date
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from model.data import load_dataset

RANDOM_STATE = 42
TEST_SIZE = 0.2
POSITIVE_LABEL = "suspicious"
LABELS = ["legitimate", "suspicious"]

MODEL_DIR = Path(__file__).resolve().parent
MODEL_PATH = MODEL_DIR / "phishing_model.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"


def build_pipeline():
    """Return an untrained TF-IDF + logistic regression pipeline."""
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    lowercase=True,
                    ngram_range=(1, 2),
                    min_df=2,
                    sublinear_tf=True,
                ),
            ),
            (
                "clf",
                LogisticRegression(
                    class_weight="balanced",
                    max_iter=1000,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )


def main():
    data = load_dataset()
    X_train, X_test, y_train, y_test = train_test_split(
        data["text"],
        data["label"],
        test_size=TEST_SIZE,
        stratify=data["label"],
        random_state=RANDOM_STATE,
    )
    print(f"Train size: {len(X_train)}  Test size: {len(X_test)}\n")

    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)

    print("Classification report (test set):")
    print(classification_report(y_test, y_pred, labels=LABELS, digits=3))

    matrix = confusion_matrix(y_test, y_pred, labels=LABELS)
    matrix_df = pd.DataFrame(
        matrix,
        index=[f"actual {label}" for label in LABELS],
        columns=[f"predicted {label}" for label in LABELS],
    )
    print("Confusion matrix (test set):")
    print(matrix_df.to_string())
    print()

    metrics = {
        "positive_class": POSITIVE_LABEL,
        "precision": round(precision_score(y_test, y_pred, pos_label=POSITIVE_LABEL), 4),
        "recall": round(recall_score(y_test, y_pred, pos_label=POSITIVE_LABEL), 4),
        "f1": round(f1_score(y_test, y_pred, pos_label=POSITIVE_LABEL), 4),
        "accuracy": round(accuracy_score(y_test, y_pred), 4),
        "confusion_matrix": {
            "labels": LABELS,
            "rows": "actual",
            "columns": "predicted",
            "matrix": matrix.tolist(),
        },
        "train_size": len(X_train),
        "test_size": len(X_test),
        "random_state": RANDOM_STATE,
        "date": date.today().isoformat(),
    }

    joblib.dump(pipeline, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(f"Model saved to {MODEL_PATH.relative_to(MODEL_DIR.parent)}")
    print(f"Metrics saved to {METRICS_PATH.relative_to(MODEL_DIR.parent)}")


if __name__ == "__main__":
    main()
