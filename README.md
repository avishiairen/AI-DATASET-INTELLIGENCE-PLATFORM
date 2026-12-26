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

## Current Status: Phase 4 (Exploratory Data Analysis)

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

Planned (Pending):
- **Optional infrastructure:** PostgreSQL persistence when the deployment requires multi-user/database storage. The current local versioned cache avoids adding a database dependency.
- **Phase 5:** Provider-abstracted LLM integration grounded strictly in computed statistics.
- **Phase 6:** Export bundles, EDA/quality reports, Docker Compose deployment.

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
