# AI Dataset Intelligence Platform

An industry-grade Data Science and AI Engineering workspace for automated dataset ingestion, quality profiling, controlled data cleaning, preprocessing, exploratory analysis, statistical relationship discovery, and evidence-backed AI explanations.

## Architecture Overview

```
ai-dataset-intelligence-platform/
├── backend/
│   ├── pyproject.toml                 # Managed with uv
│   └── app/
│       ├── main.py                    # FastAPI app factory, CORS, structured error handlers
│       ├── core/                      # Configuration & domain exceptions
│       ├── api/routes/                # Versioned REST endpoints (/api/v1/health, /datasets)
│       ├── schemas/                   # Pydantic v2 request/response contracts
│       ├── services/
│       │   ├── ingestion.py           # CSV (encoding/delimiter detection) & Excel parsing
│       │   └── type_detector.py       # Semantic column inference (numerical, categorical, datetime, text, boolean)
│       └── storage/
│           └── repository.py          # Immutable raw file archiving + JSON manifest persistence
└── frontend/
    ├── package.json                   # React 19, TypeScript, Vite, Tailwind CSS v4
    └── src/
        ├── api/                       # Typed HTTP client & dataset endpoints
        ├── types/                     # TypeScript interfaces aligned with backend schemas
        ├── components/                # Layout shell, upload dropzone, overview, preview & schema tables
        └── pages/                     # Workspace orchestration
```

## Current Status: Phases 1–6 implemented

Implemented:
- CSV ingestion with automatic encoding fallback (`utf-8-sig`, `utf-8`, `cp1252`, `latin-1`) and delimiter sniffing (`,`, `;`, `\t`, `|`).
- Excel ingestion (`.xlsx`, `.xls`) with multi-sheet discovery and live worksheet switching.
- Immutable raw file archival (`backend/storage/datasets/<id>/raw/`).
- Semantic column classification (`numerical`, `categorical`, `datetime`, `text`, `boolean`) with explicit detection rationale, null counts, unique counts, and sample values.
- Paginated JSON-safe dataset preview (`NaN`/`Inf`/`NaT` converted cleanly to `null`).
- React + TypeScript workspace UI with drag-and-drop upload, dataset switcher, preview table, and column schema inspector.

Phase 2 profiling implementation:
- Full active-sheet numerical, categorical, datetime and text profiles, memory and type distribution, missingness, exact duplicate records, mixed representations, constant/near-constant columns, identifier candidates, suspicious labels and IQR/Z-score anomaly candidates.
- Explainable structural quality assessment with explicitly indicative/unmeasurable dimensions, severity-grouped issues and recommendations; no automatic cleaning.
- Local versioned per-sheet profile cache, bounded server-side filters/pagination, and an integrated Profiling workspace with real-data visualizations.
- See [Phase 2 methodology and verification](docs/phase-2.md) for scoring, statistical conventions, limitations and the three API endpoints.

Phase 3 cleaning and preprocessing:
- Preview-first missing-value treatment, duplicate removal, text/type conversion, optional IQR treatment, categorical one-hot encoding and numerical scaling.
- Immutable raw data, per-sheet approved recipes with history/reset, real Phase 2 before/after quality metrics and CSV export.
- Explicit ML mode fits learned parameters only on training feature groups, protects the target, and exports training and holdout separately.
- See [Phase 3 workflow, API and limitations](docs/phase-3.md).

Phase 4 exploratory analysis:
- Original/cleaned distributions, histograms, box plots, categorical frequencies, scatter and grouped comparisons.
- Pearson/Spearman heatmaps with pairwise observation counts, VIF, and appropriate relationship statistics, effect sizes and reproducible permutation p-values.
- Read-only per-sheet analysis with training-only EDA in ML mode; no new dependencies.
- See [Phase 4 methodology, API and limitations](docs/phase-4.md).

Phase 5 insights:
- Evidence-backed findings with measured quality and relationship statistics, scope and recommended actions.
- Optional Gemini prioritization only after explicit approval; sends aggregate detector metadata, validates evidence IDs and falls back to local findings without an API key.
- No free-form AI-generated numerical claims, automatic cleaning or model training.

Phase 6 export and deployment:
- Self-contained HTML report, source-scoped CSV, ZIP bundle with full profile, evidence, recipe and manifest.
- Docker Compose production frontend and FastAPI backend, persistent local dataset volume, loopback-only access.
- See [Phases 5–6 methodology, API, configuration and limitations](docs/phase-5-6.md).

## Running Locally

### 1. Backend (FastAPI)

```powershell
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

API docs are available at `http://localhost:8000/docs`.

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

## Running with Docker Compose

From the repository root:

```powershell
docker compose up --build -d --wait
```

Open http://localhost:8080. Use `docker compose down` to stop while preserving the named dataset volume. The frontend proxies API traffic to the backend; no separate database or runtime API URL is required. Optional AI ranking uses `LLM_API_KEY` and `LLM_MODEL` in the backend environment (see `.env.example`); no key is required for local analysis and reporting. This is a local single-user application, not a public authenticated service.

## Running Tests & Checks

```powershell
# Backend tests & linter
cd backend
uv run pytest -v
uv run ruff check .

# Frontend TypeScript check & production build
cd frontend
npm run build
```
