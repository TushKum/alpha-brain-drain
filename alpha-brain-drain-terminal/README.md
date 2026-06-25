# Alpha Brain-Drain Terminal — Backend

A production-shaped FastAPI service that scores a company's **brain-drain
vulnerability** from executive attrition + employee sentiment, and tracks the
12-month structural trend.

It is **database-backed**: data is **ingested and persisted**, not fabricated per
request. A ticker with no ingested data returns **404** — the engine never
invents results. Synthetic demo data exists only behind a clearly-flagged seeder.

> TVS ≥ 80 = CRITICAL brain-drain risk.

---

## Architecture

```
app/
├── config.py                 # pydantic-settings: DATABASE_URL, API_KEYS, weights…
├── main.py                   # app factory, CORS, routers, lifespan
├── db/
│   ├── base.py               # DeclarativeBase
│   ├── session.py            # async engine + session + SQLite FK pragma
│   └── models.py             # ORM: Company, Departure, Review, MonthlyPoint
├── models/schemas.py         # Pydantic DTOs (read contract + ingestion contract)
├── repositories/company_repo.py   # the ONLY module that touches the ORM
├── services/
│   ├── nlp_engine.py         # TextBlob polarity + distress lexicon (run at ingest)
│   ├── scoring.py            # pure TVS math + summary builders
│   ├── historical.py         # pure velocity/acceleration/valuation analytics
│   ├── analysis_service.py   # read orchestration (repo → analytics → DTO)
│   ├── ingest_service.py     # write orchestration (validate → NLP → persist)
│   └── data_generator.py     # synthetic generators (USED ONLY BY THE SEEDER)
├── api/
│   ├── deps.py               # session + API-key auth dependencies
│   ├── routes.py             # read endpoints (analysis)
│   └── ingest.py             # write endpoints (companies + ingestion)
└── seed.py                   # CLI: create tables + seed synthetic demo companies
alembic/                      # migrations (async env.py)
tests/                        # pytest (isolated SQLite per test)
Dockerfile, docker-compose.yml
```

**Layering:** routes → services → repository → ORM. Business logic never touches a
session directly; the analytics functions are pure and unit-testable.

**Database:** SQLAlchemy 2.0 **async**. Default is a local **SQLite** file
(zero-setup); point `DATABASE_URL` at **Postgres** (`postgresql+asyncpg://…`) with
no code change. Schema is managed by **Alembic**.

---

## Quick start (SQLite)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

alembic upgrade head        # create the schema
python -m app.seed          # load synthetic demo companies (ADD, ORION, …)
uvicorn app.main:app --reload
#   → docs at http://127.0.0.1:8000/docs
```

`python -m app.seed` also creates tables if missing, so it's a one-command "get
running" step.

## Quick start (Docker + Postgres)

```bash
docker compose up --build               # Postgres + API, auto-migrated on boot
docker compose exec api python -m app.seed   # optional: load demo data
```

---

## API

### Reads (public)
| Method | Path | Purpose |
| ------ | ---- | ------- |
| `GET` | `/api/v1/analyze/{ticker}` | Snapshot: attrition + sentiment + TVS |
| `GET` | `/api/v1/analyze/{ticker}/summary` | Just the TVS score |
| `GET` | `/api/v1/historical/{ticker}` | 12-month series + velocity/acceleration/valuation |
| `GET` | `/api/v1/companies` | List companies (+ row counts) |
| `GET` | `/api/v1/companies/{ticker}` | Company detail |
| `GET` | `/api/v1/health` | Liveness + active NLP backend |

Unknown ticker → **404** (with a hint to ingest data). Malformed ticker → 422.

### Writes (require `X-API-Key`)
| Method | Path | Purpose |
| ------ | ---- | ------- |
| `POST` | `/api/v1/companies` | Register / upsert a company |
| `POST` | `/api/v1/companies/{ticker}/departures` | Ingest executive departures |
| `POST` | `/api/v1/companies/{ticker}/reviews` | Ingest reviews (**NLP-scored on write**) |
| `POST` | `/api/v1/companies/{ticker}/monthly` | Ingest / upsert monthly time-series |
| `POST` | `/api/v1/import` | One-shot bulk import of a full dataset |
| `DELETE` | `/api/v1/companies/{ticker}` | Delete a company + all its data |

Auth is a simple header check against `API_KEYS` (comma-separated). If no keys are
configured, auth is treated as disabled (dev only).

### Ingest real data → analyze it

```bash
KEY=dev-key-please-change

curl -X POST http://127.0.0.1:8000/api/v1/import \
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" -d '{
    "company": {"ticker":"ACME","name":"Acme","senior_headcount":420,"projected_valuation_usd":3200000000},
    "departures": [{"full_name":"Jane Doe","title":"VP Eng","seniority":"VP","department":"Engineering","departure_date":"2026-06-01","tenure_years":4.2,"is_regretted":true,"destination":"Direct Competitor"}],
    "reviews": [{"posted_date":"2026-05-01","rating":1,"job_title":"Engineer","status":"former","headline":"Constant restructuring","pros":"few","cons":"Burnout, layoffs, stagnant pay. Toxic."}],
    "monthly": [{"month_timestamp":"2025-01","executive_departures":0,"key_developer_attrition_rate":0.03,"average_sentiment_score":0.3}]
  }'

curl http://127.0.0.1:8000/api/v1/analyze/ACME      # is_synthetic=false, real TVS
```

---

## TVS methodology

```
TVS = ( 0.45·Attrition + 0.35·Sentiment + 0.20·Distress ) · Acceleration   (0–100)
```
- **Attrition** — saturating exponential on the annualized senior-attrition rate.
- **Sentiment** — inverted mean review polarity (NLP, −1→+1, scored at ingest).
- **Distress** — density × severity of flight-risk vocabulary (a domain lexicon
  that catches "restructuring/burnout/stagnant", which general sentiment reads as neutral).
- **Acceleration** — ×0.9–1.2 by whether exits are speeding up.

Bands: `STABLE` <40 · `WATCH` 40–59 · `ELEVATED` 60–79 · `CRITICAL` ≥80. Every
sub-score and weight is returned for full explainability.

**Historical** (`/historical`): sentiment velocity (last quarter vs. first),
attrition acceleration (now vs. ~6 months ago), and a predictive valuation
impact — if YoY attrition acceleration > 15%, flag HIGH risk and apply a 5–15%
haircut (scaled by current severity) to the company's stored projected valuation.

---

## Migrations · Tests · Config

```bash
alembic revision --autogenerate -m "describe change"   # after editing ORM models
alembic upgrade head                                    # apply

pytest                                                  # 7 tests, isolated SQLite
```

Config is env-driven (`.env` supported — see `.env.example`): `DATABASE_URL`,
`API_KEYS`, `DB_ECHO`, plus scoring weights/thresholds. The TVS weights must sum
to 1.0 or the app refuses to start.

> ⚠️ Live LinkedIn/Glassdoor scraping is out of scope (ToS + GDPR/CCPA — real
> employment records). Feed this engine via a licensed provider or
> counsel-approved pipeline through the ingestion API. The seeder's synthetic
> data is for demos only and is flagged `is_synthetic=true` everywhere.

The frontend war-room dashboard lives in [`frontend/`](frontend/README.md).
