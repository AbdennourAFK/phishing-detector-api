"""Tests for the Phishing Detector API."""

import pytest
from fastapi.testclient import TestClient

from app.main import app, limiter

PARCEL_MESSAGE = (
    "Your parcel could not be delivered. Pay a $1.99 fee via this link: "
    "http://bit.ly/abc123"
)
LUNCH_MESSAGE = "Hey, are we still meeting for lunch tomorrow at 12?"


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Clear the rate limiter so tests do not influence each other."""
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def client():
    # Using TestClient as a context manager runs the lifespan, which loads the model.
    with TestClient(app) as test_client:
        yield test_client


def test_root_redirects_to_docs(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/docs"


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "text, expected_label",
    [(PARCEL_MESSAGE, "suspicious"), (LUNCH_MESSAGE, "legitimate")],
    ids=["parcel", "lunch"],
)
def test_check_labels_and_response_shape(client, text, expected_label):
    response = client.post("/check", json={"text": text})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"phishing_probability", "label", "advice"}
    assert body["label"] == expected_label
    assert 0 <= body["phishing_probability"] <= 1
    assert isinstance(body["advice"], str) and body["advice"]


@pytest.mark.parametrize(
    "payload",
    [
        {"text": ""},
        {"text": "   \n\t  "},
        {"text": "a" * 5001},
        {},
        {"text": 12345},
    ],
    ids=["empty", "whitespace-only", "too-long", "missing-text", "not-a-string"],
)
def test_check_invalid_input_returns_422(client, payload):
    response = client.post("/check", json=payload)
    assert response.status_code == 422


def test_check_accepts_exactly_5000_characters(client):
    response = client.post("/check", json={"text": "a" * 5000})
    assert response.status_code == 200


def test_check_rate_limit_returns_429_on_11th_request(client):
    for _ in range(10):
        response = client.post("/check", json={"text": LUNCH_MESSAGE})
        assert response.status_code == 200

    response = client.post("/check", json={"text": LUNCH_MESSAGE})
    assert response.status_code == 429
    assert "Rate limit exceeded" in response.json()["detail"]


def test_rate_limit_is_per_forwarded_client_ip(client):
    first_client = {"X-Forwarded-For": "203.0.113.1, 10.0.0.1"}
    second_client = {"X-Forwarded-For": "203.0.113.2"}
    for _ in range(10):
        client.post("/check", json={"text": LUNCH_MESSAGE}, headers=first_client)

    blocked = client.post("/check", json={"text": LUNCH_MESSAGE}, headers=first_client)
    other = client.post("/check", json={"text": LUNCH_MESSAGE}, headers=second_client)
    assert blocked.status_code == 429
    assert other.status_code == 200


def test_health_is_not_rate_limited(client):
    for _ in range(15):
        assert client.get("/health").status_code == 200
