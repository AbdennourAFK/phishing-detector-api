# Phishing Detector API

A small public REST API that estimates how likely an SMS or email text is phishing.

- **Live API:** https://phishing-detector-api-p1sb.onrender.com
- **Interactive docs:** https://phishing-detector-api-p1sb.onrender.com/docs

## Problem

Phishing by SMS ("smishing") and email keeps growing. Belgium is a clear example: in the first ten months of 2026, more than 9.8 million suspicious messages were forwarded to suspicious@safeonweb.be, and the federal police recorded 8,662 phishing offences in 2024 and 11,292 in 2025 ([source: Centre for Cybersecurity Belgium and the federal police, via a CCB press release (in Dutch)](https://blog.forumforthefuture.be/nl/article/black-friday-luidt-drukke-periode-voor-online-oplichters-in./33092)).

Many people receive a suspicious message and are not sure whether it is safe. A quick second opinion helps them pause before they click a link or share personal data.

## Solution

The API takes the text of an SMS or email and returns:

- a **phishing probability** between 0 and 1,
- a **label**: `suspicious` (probability ≥ 0.5) or `legitimate`,
- short, country-neutral **advice**.

It is meant as a building block. Possible users are developers of messaging apps, browser extensions or chatbots, helpdesks that triage reported messages, and awareness or training tools. It does not replace a reporting service such as [Safeonweb](https://safeonweb.be) in Belgium: users should still report suspicious messages to their national reporting service.

## Usage

Base URL: `https://phishing-detector-api-p1sb.onrender.com`

| Method | Endpoint  | Description                                        | Rate limited |
|--------|-----------|----------------------------------------------------|--------------|
| POST   | `/check`  | Estimate how likely a text is phishing             | Yes, 10/min per IP |
| GET    | `/health` | Health check, returns `{"status": "ok"}`           | No           |
| GET    | `/`       | Redirects to the interactive docs at `/docs`       | No           |

### Request

`text` is required and must be 1 to 5000 characters (after removing leading and trailing whitespace).

**curl**

```bash
curl -X POST "https://phishing-detector-api-p1sb.onrender.com/check" \
  -H "Content-Type: application/json" \
  -d '{"text": "Your parcel could not be delivered. Pay a $1.99 fee via this link: http://bit.ly/abc123"}'
```

**PowerShell**

```powershell
$body = '{"text": "Your parcel could not be delivered. Pay a $1.99 fee via this link: http://bit.ly/abc123"}'
Invoke-RestMethod -Method Post -Uri "https://phishing-detector-api-p1sb.onrender.com/check" `
  -ContentType "application/json" -Body $body
```

### Response (HTTP 200)

```json
{
  "phishing_probability": 0.63,
  "label": "suspicious",
  "advice": "In doubt? Do not click any links or share personal data. Contact the sender through an official channel and report the message to your national phishing reporting service."
}
```

For a legitimate-looking text such as `"Hey, are we still meeting for lunch tomorrow at 12?"` the API returns a probability of `0.12`, the label `legitimate` and the advice *"No strong phishing signals found, but stay cautious with unexpected links or requests for personal data."*

![POST /check on the live API returning a suspicious label](docs/screenshots/public-check.png)

### Invalid input (HTTP 422)

An empty or whitespace-only text, a text longer than 5000 characters, a missing `text` field or a non-string value returns HTTP 422. Example for `{"text": "   "}`:

```json
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": [
        "body",
        "text"
      ],
      "msg": "String should have at least 1 character",
      "input": "   ",
      "ctx": {
        "min_length": 1
      }
    }
  ]
}
```

### Too many requests (HTTP 429)

The 11th request to `/check` within one minute from the same IP returns:

```json
{ "detail": "Rate limit exceeded: 10 per 1 minute. Please try again later." }
```

## Model and results

- **Data:** 5,971 English SMS messages, labelled `ham`, `spam` and `smishing` (see [Dataset](#dataset)). After removing duplicate texts, 5,831 messages remain: 4,834 legitimate (82.9%) and 997 suspicious (17.1%).
- **Label mapping:** `spam` + `smishing` → `suspicious`, `ham` → `legitimate`.
- **Model:** a scikit-learn pipeline with a TF-IDF vectorizer (words and word pairs) and logistic regression with `class_weight="balanced"` to compensate for the class imbalance.
- **Evaluation:** stratified 80/20 train/test split with a fixed random seed (42): 4,664 training and 1,167 test messages.

Results on the held-out test set, with `suspicious` as the positive class (from [model/metrics.json](model/metrics.json)):

| Metric    | Value |
|-----------|-------|
| Precision | 0.984 |
| Recall    | 0.930 |
| F1 score  | 0.956 |
| Accuracy  | 0.985 |

Confusion matrix (test set):

|                       | Predicted legitimate | Predicted suspicious |
|-----------------------|---------------------:|---------------------:|
| **Actual legitimate** | 964                  | 3                    |
| **Actual suspicious** | 14                   | 186                  |

**Why recall matters most:** a missed phishing message (false negative) can lead to stolen credentials or money, while a false alarm only costs the user a moment of extra caution. Recall measures how many real phishing messages the model catches: 186 of 200 here. Accuracy alone would be misleading, because a model that labels everything as legitimate would already score about 83% on this data.

## Security

- **Input validation** (Pydantic): `text` must be a string of 1 to 5000 characters. Leading and trailing whitespace is removed before the check, so whitespace-only text is rejected. Invalid input returns HTTP 422.
- **Rate limiting** (slowapi): `POST /check` allows 10 requests per minute per client IP. Further requests return HTTP 429. `GET /health` is not rate limited.
- **No secrets and no stored data:** the API needs no API keys and uses no paid AI services. Submitted texts are only used to compute the prediction; they are not stored or logged by the application.

![Eleven requests to the live API: ten return 200, the eleventh returns 429](docs/screenshots/public-rate-limit.png)

## Limitations

- **English SMS only.** The model is trained on English SMS messages, so predictions on Dutch or French messages, and on emails, are less reliable.
- **Data quality.** About 145 texts in the dataset contain broken characters (for example `�` instead of `£`). They were kept as they are.
- **Scores, not guarantees.** The probability is a model score, not a calibrated certainty. A low score does not prove that a message is safe.
- **Cold starts.** The free Render instance sleeps after a period of inactivity. The first request after that can take about 50 seconds.
- **Rate limit bypass.** The rate limit uses the first IP in the `X-Forwarded-For` header, set by Render's proxy. A client that spoofs this header could bypass the limit.

## Possible improvements

- Machine-translate the dataset to Dutch and French with a free local model such as `opus-mt-en-nl`, and train a multilingual model.
- Add email data to the training set.
- Calibrate the probabilities (for example with `CalibratedClassifierCV`) so scores are closer to real likelihoods.
- Trusted-proxy handling for rate limiting: only accept `X-Forwarded-For` values added by known proxies.

## Run locally

Requirements: Windows with Python 3.12.

```powershell
# 1. Create and activate a virtual environment
py -3.12 -m venv .venv
.venv\Scripts\activate

# 2. Install runtime and development dependencies
python -m pip install -r requirements-dev.txt

# 3. (Optional) Retrain the model.
#    Download the dataset (see below) into data/raw/Dataset_5971.csv first.
python -m model.train

# 4. Start the API, then open http://127.0.0.1:8000/docs
python -m uvicorn app.main:app --reload

# 5. Run the tests (in a second terminal, with the venv activated)
python -m pytest -v
```

The trained model (`model/phishing_model.joblib`) is included in the repository, so step 3 is only needed to retrain it.

## Dataset

Mishra, S., & Soni, D. (2022). *SMS Phishing Dataset for Machine Learning and Pattern Recognition* (Version 1) [Data set]. Mendeley Data. https://data.mendeley.com/datasets/f45bkkt8pr/1

Licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The raw data is **not** included in this repository; download it from Mendeley Data to retrain the model.

## Development

This project was developed in VS Code with the help of [Claude Code](https://claude.com/claude-code) as an AI coding assistant. All code was reviewed, tested and deployed by the developer.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
