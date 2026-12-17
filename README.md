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

## Current Status: Phase 2 (Data Profiling)

Implemented:
- CSV ingestion with automatic encoding fallback (`utf-8-sig`, `utf-8`, `cp1252`, `latin-1`) and delimiter sniffing (`,`, `;`, `\t`, `|`).
- Excel ingestion (`.xlsx`, `.xls`) with multi-sheet discovery and live worksheet switching.
- Immutable raw file archival (`backend/storage/datasets/<id>/raw/`).
- Semantic column classification (`numerical`, `categorical`, `datetime`, `text`, `boolean`) with explicit detection rationale, null counts, unique counts, and sample values.
- Paginated JSON-safe dataset preview (`NaN`/`Inf`/`NaT` converted cleanly to `null`).
- React + TypeScript workspace UI with drag-and-drop upload, dataset switcher, preview table, and column schema inspector.

Implemented Phase 2 profiling:
- Full active-sheet profiling: nulls/blank strings, exact duplicate rows, constant columns, padded strings, non-finite numeric values, basic statistics and IQR outliers.
- Transparent heuristic score (60% completeness, 25% row uniqueness, 15% non-finite-cell-free rate). No automatic cleaning or raw-data changes.
- Interactive Profiling tab and `GET /api/v1/datasets/{id}/profile`.

Planned (Pending):
- **Phase 2 (remaining):** PostgreSQL persistence.
- **Phase 3:** Controlled data cleaning & ML-safe preprocessing engine with raw-vs-cleaned diff and transformation logs.
- **Phase 4:** Plotly EDA & statistical relationship engine (Pearson/Spearman, multicollinearity, categorical/numerical tests).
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
