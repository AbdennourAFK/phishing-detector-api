# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

**Phishing Detector API**: a small public REST API that estimates how likely an SMS or email text is phishing.
Problem context (Belgium): in the first ten months of 2026, more than 9.8 million suspicious messages were forwarded to suspicious@safeonweb.be, and the federal police recorded 8,662 phishing offences in 2024 and 11,292 in 2025 (source: Centre for Cybersecurity Belgium).

## Language rules

- Everything in this repository is written in **English**: code, comments, docstrings, README, commit messages, test examples and API responses.
- The developer may write prompts in Dutch. Still answer with English code and files.

## Environment

- Windows, VS Code with the Claude Code extension, GitHub Desktop.
- Python 3.12 in a virtual environment: `py -3.12 -m venv .venv`, activate with `.venv\Scripts\activate`.
- Use Windows-friendly commands and paths in instructions.
- No paid AI APIs and no API keys.

## Tech stack

- Model: scikit-learn, **TF-IDF + logistic regression** with `class_weight="balanced"`. Saved with `joblib`.
- API: **FastAPI** (auto docs at `/docs`), input validation with **Pydantic**, rate limiting with **slowapi** (10 requests per minute per IP).
- Hosting: **Render** (free web service, native Python, no Docker). Python version from `.python-version` (3.12.10).
  - Build command: `pip install -r requirements.txt`
  - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Dependencies: `requirements.txt` holds runtime packages only (exact versions). `requirements-dev.txt` adds pandas (training), pytest and httpx; install it locally with `.venv\Scripts\python -m pip install -r requirements-dev.txt`.

## Dataset

- *SMS Phishing Dataset for Machine Learning and Pattern Recognition* (Mishra & Soni, 2022), Mendeley Data, CC BY 4.0: https://data.mendeley.com/datasets/f45bkkt8pr/1
- 5,971 English SMS messages labelled `ham`, `spam`, `smishing`.
- Label mapping: `spam` + `smishing` → `"suspicious"`, `ham` → `"legitimate"`.
- Classes are imbalanced: focus on **recall** for the `suspicious` class.
- Raw data is not committed (listed in `.gitignore`). Credit the source in the README.

## Evaluation

Report precision, recall, F1 and the confusion matrix on a held-out test set (stratified split, fixed random seed).

## API contract

`POST /check`

```json
{ "text": "Your parcel could not be delivered. Pay a $1.99 fee via this link: ..." }
```

Response:

```json
{
  "phishing_probability": 0.94,
  "label": "suspicious",
  "advice": "In doubt? Do not click any links or share personal data. Contact the sender through an official channel and report the message to your national phishing reporting service."
}
```

- `text` is required, 1 to 5000 characters. Invalid input → HTTP 422.
- Too many requests → HTTP 429.
- `label` is either `"suspicious"` or `"legitimate"`.
- `advice` is generic and country-neutral: no country-specific email addresses in API responses. Safeonweb (suspicious@safeonweb.be) is mentioned only in the README, as a Belgian example of a reporting service.

`GET /health` → `{"status": "ok"}`

## Known limitation

The model is trained on English SMS messages only, so predictions on Dutch or French messages are less reliable. This must be stated in the README under *Limitations*.

## Possible improvements (not in scope now)

- Machine-translate the dataset to Dutch and French with a free local model (e.g. `opus-mt-en-nl`) and train a multilingual model.

## README must cover

Problem, solution, usage with an example request and response, model and results, security (validation and rate limiting), limitations, dataset source, how Claude Code was used, licence (MIT).

## Working style

- Work one step at a time and keep changes small.
- After each step, say which command to run to verify it.
