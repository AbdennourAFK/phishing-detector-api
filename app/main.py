"""FastAPI app that estimates how likely an SMS or email text is phishing."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import joblib
from fastapi import FastAPI
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = PROJECT_ROOT / "model" / "phishing_model.joblib"

POSITIVE_LABEL = "suspicious"
THRESHOLD = 0.5

ADVICE = {
    "suspicious": (
        "In doubt? Do not click any links or share personal data. Contact the "
        "sender through an official channel and report the message to your "
        "national phishing reporting service."
    ),
    "legitimate": (
        "No strong phishing signals found, but stay cautious with unexpected "
        "links or requests for personal data."
    ),
}

model_state = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the model once at startup."""
    pipeline = joblib.load(MODEL_PATH)
    model_state["pipeline"] = pipeline
    model_state["positive_index"] = list(pipeline.classes_).index(POSITIVE_LABEL)
    yield
    model_state.clear()


app = FastAPI(
    title="Phishing Detector API",
    description=(
        "Estimates how likely an SMS or email text is phishing, using a "
        "TF-IDF + logistic regression model trained on English SMS messages."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


class CheckRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        description="The SMS or email text to check.",
        examples=[
            "Your parcel could not be delivered. Pay a $1.99 fee via this link: "
            "http://bit.ly/abc123"
        ],
    )


class CheckResponse(BaseModel):
    phishing_probability: float = Field(
        ..., ge=0, le=1, description="Estimated probability that the text is phishing."
    )
    label: Literal["suspicious", "legitimate"]
    advice: str


@app.post("/check", response_model=CheckResponse)
def check(request: CheckRequest) -> CheckResponse:
    """Estimate how likely the given text is phishing."""
    pipeline = model_state["pipeline"]
    probability = float(
        pipeline.predict_proba([request.text])[0][model_state["positive_index"]]
    )
    label = "suspicious" if probability >= THRESHOLD else "legitimate"
    return CheckResponse(
        phishing_probability=round(probability, 2),
        label=label,
        advice=ADVICE[label],
    )


@app.get("/health")
def health() -> dict:
    """Simple health check."""
    return {"status": "ok"}
