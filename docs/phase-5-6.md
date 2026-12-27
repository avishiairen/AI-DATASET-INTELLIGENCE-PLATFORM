# Phases 5 and 6 — Insights, reporting and deployment

## Insights

Select **AI Insights**, and choose the original dataset or the current approved cleaned dataset. Findings come from the Phase 2 quality engine and Phase 4 Pearson correlations. The local results are always available without an API key. Each entry includes an evidence ID, affected columns, measured counts or coefficient, an explanation and a recommended next action. Nothing changes the dataset.

The summary includes up to ten highest-priority quality issues and up to five strong Pearson relationships (absolute r at least 0.7 with at least ten complete finite pairs). It examines the first twelve eligible numerical columns, excluding detected identifiers and constants, and reports coverage. This is a focused exploratory scan, not all possible relationships, a significance test or a causal analysis. Use the Relationships workspace for specific pairs and inference. The structural quality score retains the Phase 2 coverage and limitations.

### Optional Gemini prioritization

The existing provider configuration is supported without a new SDK. Set `LLM_PROVIDER=gemini`, `LLM_API_KEY` and optionally `LLM_MODEL` in the backend environment. The default model ID is configurable; availability depends on the provider account. For local development copy the relevant settings to `backend/.env`; Docker Compose reads root `.env`. Never put the key into frontend variables or version control.

External requests are **opt-in per request**. Only fixed detector labels/IDs and aggregate counts, percentages and coefficients are sent after the user explicitly approves. No raw rows, file names, column names, category labels, user text or API key in the request body are included. Aggregate statistics may still be sensitive; leave the provider disabled if they must stay local. Provider calls may incur charges. They use a fixed HTTPS endpoint, a bounded response and timeout. Gemini returns only an ordered list of existing evidence IDs; the server validates that it includes every ID exactly once, rejects invented/missing/duplicate IDs, and renders the same measured explanations locally. The model does not generate new facts or arbitrary recommendations. Invalid responses, unavailable keys and provider/network failures preserve the offline findings and a visible warning. Live provider verification requires a valid user-configured key; automated tests mock the transport.

## Reports

Open **Export & Reports**, choose a source and download:
- HTML: self-contained, escaped, print-ready report with dataset overview, quality dimensions, verified findings, column statistics (first 100), issues (first 50) and approved transformation history.
- CSV: all rows and columns of the selected analysis scope, without index.
- ZIP: HTML report, CSV, full structured profile, verified insights, current recipe and manifest. All files reflect the same recipe revision; the ZIP includes the original recipe history even if original source is selected. Original source data has not had those transformations applied.

In ML mode both original and cleaned insight/report sources use only training rows; the holdout export remains separate in Phase 3. Phase 1/2 exploratory raw profiling remains full-data. CSV retains values including formula-looking strings; import as data rather than executable spreadsheet formulas. CSV is not a typed serialization. Reports use local verified findings; exporting does not invoke or require the LLM or retain the model's temporary ordering.

## API

All paths below are relative to `/api/v1/datasets/{id}` and accept optional `sheet_name` and `source=original|cleaned`.

| Method | Path | Description |
| --- | --- | --- |
| GET | /insights | Verified insight report, source, scope, current revision and AI availability |
| POST | /insights/prioritize | Requires JSON revision and approved=true; returns validated optional provider ranking |
| GET | /reports | format=html, csv or zip; pass revision to reject stale downloads (409) |

## Deployment

Run `docker compose up --build -d --wait` from the repository root, then open http://localhost:8080. The frontend serves the production build via Nginx, proxies API requests to FastAPI, and only binds to loopback. The backend stores datasets and recipes in a named volume; there is no database. Use `docker compose down` to stop without deleting the volume. Do not use `down -v` unless you intentionally want to delete stored datasets. An optional root .env can override APP_PORT or configure Gemini.

The app is intended for local/single-user or trusted private environments. It has no authentication or tenant isolation. Do not expose this deployment directly to the public internet; add access control and HTTPS first. Provider secrets remain on the backend. Containers and CI use the existing lockfiles. Live hosted deployment is not performed without a specified environment.

## Verification

Run the backend tests and Ruff, then the frontend TypeScript/Vite build as documented in the README. The platform GitHub Actions workflow also builds the Docker stack, checks the HTTP proxy, uploads a synthetic CSV, verifies EDA/insights, downloads a valid ZIP archive and checks the rendered frontend in headless Chrome.
