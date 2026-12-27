# AI Dataset Intelligence Platform

[![Platform checks](https://github.com/avishiairen/AI-DATASET-INTELLIGENCE-PLATFORM/actions/workflows/phase2-checks.yml/badge.svg?branch=main)](https://github.com/avishiairen/AI-DATASET-INTELLIGENCE-PLATFORM/actions/workflows/phase2-checks.yml)

A local-first data analysis workspace that takes a raw CSV or Excel file through profiling, quality assessment, approved data cleaning, exploratory analysis, evidence-backed insights and export. It makes the intermediate decisions visible instead of treating data preparation as a black box.

**React · TypeScript · FastAPI · Python · Pandas**

## What it does

| Phase | Capability |
| --- | --- |
| 1. Ingestion | CSV encoding and delimiter detection, Excel sheet selection, column type inference, paginated preview and immutable raw-file storage. |
| 2. Profiling | Numerical, categorical, datetime and text statistics; missing values, duplicates, anomaly candidates, explainable quality scores and actionable issues. |
| 3. Cleaning | Preview and approve missing-value strategies, deduplication, text/type conversion, outlier treatment, one-hot encoding and scaling. Compare quality before and after, inspect history, reset or export. |
| 4. Exploratory analysis | Distributions, box plots, scatter plots, group comparisons, Pearson/Spearman correlations, VIF, relationship statistics and effect sizes. |
| 5. Insights | Prioritized findings based on measured evidence, with optional Gemini ranking after explicit consent. Local insights work without an API key. |
| 6. Reporting | Download HTML reports, CSV files or a ZIP bundle with data, profile, insights, transformation history and provenance. |

Original data is preserved. In ML preprocessing mode, learned parameters are fitted on training features only, the target is protected, and training and holdout exports are separate. EDA, insights and reports use the training scope in this mode; initial raw profiling is full-data exploration.

## Quick start

Clone the repository:

```powershell
git clone https://github.com/avishiairen/AI-DATASET-INTELLIGENCE-PLATFORM.git
cd AI-DATASET-INTELLIGENCE-PLATFORM
```

Choose either option below. Docker and an AI API key are **not required**.

### Option A — Docker Compose

Requires Docker Desktop (Windows/macOS) or Docker Engine with Compose. Start Docker and wait for its engine to be ready. From the repository root:

```powershell
docker compose up --build -d --wait
```

Open [http://localhost:8080](http://localhost:8080). This starts the frontend and backend together, using a persistent local dataset volume and a same-origin API proxy.

Stop the application using `docker compose down` (stored datasets are retained). Only use `docker compose down -v` if you intend to delete the stored datasets.

### Option B — Run without Docker

Requires Python 3.12, [uv](https://docs.astral.sh/uv/), and Node.js 22 with npm.

Open two terminals at the repository root.

**Terminal 1 — backend**

```powershell
cd backend
uv sync --locked --python 3.12
uv run uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — frontend**

```powershell
cd frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). API documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs); the Vite development server proxies API requests automatically.

## Try the workflow

1. Upload [sample_data/customer_transactions.csv](sample_data/customer_transactions.csv).
2. Inspect the dataset overview and profiling workspace. The sample contains 8 rows, 7 columns and 2 missing cells.
3. In cleaning, preview a median imputation for `order_amount`. Review the change and approve it; this leaves one missing cell.
4. Explore distributions and relationships using the original or cleaned data.
5. Open AI Insights for locally computed evidence and recommendations.
6. In Export & Reports, choose the data source and download the HTML, CSV or ZIP report.

## Architecture

```text
frontend/          React, TypeScript, Vite and Tailwind CSS
  src/api/         Typed API client
  src/components/  Workspace views and reusable UI
  src/pages/       Dataset workflow
backend/           FastAPI and Python, managed with uv
  app/api/         Versioned REST routes (/api/v1)
  app/schemas/     Pydantic response and request contracts
  app/services/    Ingestion, profiling, cleaning, EDA, insights and reports
  app/storage/     Raw files, metadata, approved recipes and profile cache
  tests/           Calculation and API integration tests
docs/              Statistical methods, supported operations and limitations
sample_data/       Example dataset
compose.yaml       Optional local container setup
```

The application stores data on the local filesystem; there is no database to install. Ingestion accepts CSV, XLSX and XLS files up to 50 MB by default.

## Optional AI configuration

See [`.env.example`](.env.example). For Docker, copy the relevant settings to a root `.env`; for manual runs, put backend settings in `backend/.env`. Set `LLM_PROVIDER=gemini`, `LLM_API_KEY` and optionally `LLM_MODEL` to an available model for your account.

The provider is used only when you explicitly approve the optional ranking request. It receives aggregate detector metadata, not raw rows, column names or file names, and may only reorder validated evidence IDs. Aggregate statistics can still be sensitive. The app does not generate new numerical claims through the model. Never commit keys or place them in frontend configuration.

## Tests and project documentation

From separate terminals starting at the repository root:

```powershell
cd backend
uv sync --locked --python 3.12
uv run pytest -v
uv run ruff check .
```

```powershell
cd frontend
npm ci
npm run build
```

[GitHub Actions](https://github.com/avishiairen/AI-DATASET-INTELLIGENCE-PLATFORM/actions) runs backend tests and linting, the frontend production build, a Docker/API integration smoke test and a headless Chrome rendering check.

- [Phase 2 — Profiling and quality methodology](docs/phase-2.md)
- [Phase 3 — Cleaning and leakage-aware preprocessing](docs/phase-3.md)
- [Phase 4 — Exploratory data analysis and statistics](docs/phase-4.md)
- [Phases 5–6 — Insights, reporting and deployment](docs/phase-5-6.md)

## Scope and limitations

This is a local, single-user analytics application, not an authenticated multi-tenant service. Do not expose it directly to the public internet. Quality scores are structural indicators, not guarantees of domain validity; exploratory associations are not evidence of causation. Live Gemini requests require a valid key and model; automated tests mock that external transport. No model training or public hosting is included.
