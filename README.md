# PII Detection and Privacy Preservation API

A practical MVP of the workflow in the source project: unstructured text → preprocessing and tokenization → DeBERTaV3 + RoBERTa token classification → soft voting → risk-based thresholds → regex supplementation → span fusion → redaction → sanitized output.

This is a pipeline implementation, not a trained PII benchmark. General NER checkpoints can identify person, location and organization entities, but do not reliably identify every PII category. For a real deployment, fine-tune and evaluate both token classifiers on a properly governed PII dataset. No performance metrics are claimed here.

## Features

- Interactive dashboard at `/` with Overview, Analyze, System workflow, Model ensemble, Risk thresholds, Regex detection, Fusion & redaction, Analysis history, and Privacy design sections; FastAPI docs remain at `/docs`.
- Two configurable Hugging Face token-classification models; independently loaded and combined by character-aligned soft voting.
- Configurable category-specific risk thresholds.
- Per-analysis sensitivity profiles: balanced defaults, more-sensitive cutoffs, or more-selective cutoffs. Regex checks are unchanged; profile-specific thresholds are saved with sanitized analysis metadata.
- Supplementary regex rules for email, phone, SSN, and credit card patterns.
- Overlap fusion and deterministic redaction (`[REDACTED:CATEGORY]`).
- PostgreSQL persistence through Psycopg 3. Only sanitized text and analysis metadata are stored; raw input and matched PII values are not persisted or returned.
- `/health` readiness endpoint and unit tests for fusion, thresholds, regex detection, and redaction.
- Authentication intentionally deferred.

## Project structure

```text
pii-privacy-api/
├── app/
│   ├── api/routes.py
│   ├── core/config.py
│   ├── db/connection.py
│   ├── db/repository.py
│   ├── db/schema.sql
│   ├── models/schemas.py
│   ├── services/{ensemble,preprocess,regex_detector,redaction,thresholds}.py
│   ├── main.py
│   └── static/{index.html,styles.css,app.js}
├── tests/
├── .env.example
├── compose.yaml
└── pyproject.toml
```

## Run locally

Requirements: Python 3.11+, Docker with Compose, and network access on first model load (Hugging Face checkpoints are downloaded and cached). The two default checkpoints are configurable; each must be a Hugging Face token-classification model with a usable `id2label` map.

1. Open a terminal in this directory and copy `.env.example` to `.env`.
2. Start PostgreSQL: `docker compose up -d db`.
3. Create a virtual environment and install dependencies:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -e ".[dev]"
   ```

4. Start the API: `uvicorn app.main:app --reload`.
5. Visit `http://127.0.0.1:8000/` for the visual text-entry app, or `http://127.0.0.1:8000/docs` for the API docs.

The visual dashboard displays the redacted output, detected categories with source and confidence, configured thresholds, both model checkpoints, the workflow, regex coverage, privacy design notes, and saved sanitized analyses. It never displays matched original values.

The first analysis downloads both model checkpoints and can take several minutes. Set `MODEL_DEVICE=cpu` to force CPU inference. The default DeBERTaV3 and RoBERTa checkpoints are general NER models, not PII-specific models. Their NER labels are normalized to `PERSON`, `LOCATION`, and `ORGANIZATION`; regex adds the structured categories. If a configured checkpoint is unavailable, analysis returns an error rather than silently switching to a different detector.

To run tests: `python -m pytest`.

## REST API

### `POST /v1/analyze`

Request:

```json
{
  "text": "Email me at alex@example.com or call 212-555-0199.",
  "redaction_token": null,
  "sensitivity_profile": "balanced"
}
```

Response (example shape; model detections vary):

```json
{
  "analysis_id": "uuid",
  "redacted_text": "Email me at [REDACTED:EMAIL] or call [REDACTED:PHONE].",
  "risk_thresholds": {"SSN": 0.45, "EMAIL": 0.70},
  "detections": [
    {"start": 12, "end": 29, "entity_type": "EMAIL", "confidence": 1.0, "source": "regex"}
  ],
  "detection_count": 2,
  "models": ["...deberta...", "...roberta..."]
}
```

Offsets are zero-based Python string offsets with exclusive `end`. The API never returns detected source strings. `redaction_token` is optional and must be 1–40 characters; its default is `[REDACTED:{entity_type}]`.

`sensitivity_profile` may be `balanced`, `sensitive`, or `selective`. The sensitive profile lowers model thresholds by 0.15; selective raises them by 0.10; both are clamped to the 0.05–0.99 range. These are configurable demonstration profiles, not statistically calibrated operating points. Regex checks are not affected.

### `GET /v1/analyses/{analysis_id}`

Fetches a previously persisted result. It contains sanitized text, spans and metadata only.

### `GET /v1/analyses?limit=10`

Lists recent sanitized analyses. `limit` can be from 1 to 50.

### `GET /v1/config`

Returns configured model IDs, risk thresholds, input size limit, and supplementary regex categories for the dashboard.

### `GET /health`

Returns application and PostgreSQL readiness. Model weights load lazily on the first analysis request.

## Persistence and privacy notes

The `analyses` table stores a UUID, creation time, input character count, redacted text, and JSON detection metadata. The original text is held in process memory only while the request is handled, then discarded. Logs do not include request bodies or detection values. Apply appropriate access controls, retention, TLS, backup encryption, and operational review before production use. This MVP does not claim GDPR or HIPAA compliance.

## Extending the MVP

1. Fine-tune both models for a shared BIO tag set that includes the PII categories required by the deployment.
2. Calibrate `RISK_THRESHOLDS` on a representative validation set and document category-specific tradeoffs.
3. Add authentication, user-scoped access, retention/deletion, audit controls, and secure document upload after the core pipeline is validated.
