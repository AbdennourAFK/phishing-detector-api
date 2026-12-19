"""FastAPI app that estimates how likely an SMS or email text is phishing."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import joblib
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, StringConstraints
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = PROJECT_ROOT / "model" / "phishing_model.joblib"

POSITIVE_LABEL = "suspicious"
THRESHOLD = 0.5
MAX_TEXT_LENGTH = 5000
RATE_LIMIT = "10/minute"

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


def client_ip(request: Request) -> str:
    """Return the client IP used as the rate limit key.

    The app runs behind a hosting proxy, so the first IP in X-Forwarded-For
    is the original client. Without that header, use the remote address.
    """
    forwarded_for = request.headers.get("x-forwarded-for", "")
    first_ip = forwarded_for.split(",")[0].strip()
    return first_ip or get_remote_address(request)


limiter = Limiter(key_func=client_ip)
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
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    """Return a clear JSON body when a client sends too many requests."""
    return JSONResponse(
        status_code=429,
        content={"detail": f"Rate limit exceeded: {exc.detail}. Please try again later."},
    )


class CheckRequest(BaseModel):
    text: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXT_LENGTH),
    ] = Field(
        ...,
        description=(
            "The SMS or email text to check: 1 to 5000 characters after leading "
            "and trailing whitespace is removed."
        ),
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
@limiter.limit(RATE_LIMIT)
def check(request: Request, payload: CheckRequest) -> CheckResponse:
    """Estimate how likely the given text is phishing."""
    pipeline = model_state["pipeline"]
    probability = float(
        pipeline.predict_proba([payload.text])[0][model_state["positive_index"]]
    )
    label = "suspicious" if probability >= THRESHOLD else "legitimate"
    return CheckResponse(
        phishing_probability=round(probability, 2),
        label=label,
        advice=ADVICE[label],
    )


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    """Redirect the base URL to the interactive docs. Not rate limited."""
    return RedirectResponse(url="/docs")


@app.get("/health")
def health() -> dict:
    """Simple health check. Not rate limited."""
    return {"status": "ok"}
