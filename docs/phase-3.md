# Phase 3 — Data cleaning and preprocessing

Open an uploaded dataset and choose **Cleaning & Preprocessing**. Select one operation and a column, preview the result, then click **Approve & apply**. The original file, metadata, preview and Phase 2 profiling endpoints are never altered. The cleaning comparison uses the same Phase 2 profiling engine, including its assessment coverage; better missingness or higher scores do not prove better data.

## Supported operations

- Missing values: null, empty and whitespace-only strings; fill with mean, median, mode (first observed tied mode), or an explicit constant; drop affected rows in analysis mode. Literal labels such as `N/A` and `Unknown` are retained.
- Exact duplicate rows: keep the first occurrence, analysis mode only.
- Text: trim, lowercase, uppercase and convert to text without changing nulls. Convert to numeric (invalid/infinite values become null) or datetime with an explicit strptime format (invalid values become null; parsed dates use UTC).
- Outliers: optional Tukey fences Q1 − 1.5×IQR and Q3 + 1.5×IQR; cap, or remove in analysis mode. At least four fitting observations and a positive finite IQR are required. Outliers are not automatically assumed to be mistakes.
- Encoding: one-hot encoding on fitting categories, plus a missingness indicator. Unknown holdout categories produce all-zero category indicators. Guard against column-name collisions, more than 50 fitted categories, and expansions above 10 million cells. Convert mixed or numeric categories to text first.
- Scaling: standardization uses training mean and population standard deviation (ddof=0); min-max uses training minimum and range. Zero spread and non-finite numerical values are rejected; missing values remain missing unless explicitly imputed. Holdout values can be outside [0, 1].

## ML-safe fitting

Two modes are intentionally separate:
- **Exploratory analysis:** fits on all rows; not suitable for ML model evaluation.
- **ML (train/holdout):** choose a protected target and a training share before applying the first operation. A deterministic hash of original feature rows (excluding the target) groups identical features into one partition, then assigns groups by hash order. The share is an approximate group proportion, not an exact row proportion. All fitted statistics and category vocabularies use training rows only. The same fitted transformation is used for holdout. The target cannot be transformed and row removal is disabled to preserve memberships. Previews, quality scores and affected-row counts show training only. Export training and holdout as separate CSVs with identical feature columns.
- Recipe mode, target and split percentage are locked after the first approval; reset to change them.
- This is a simple holdout workflow, not cross-validation, stratification, time-series splitting, entity/group-aware splitting, feature selection or model training. Use an appropriate split externally where those constraints apply. Exact-feature grouping is not enough to prevent near-duplicate/entity leakage; inspect only training data while choosing transformations. Phase 1 ingestion and Phase 2 raw profiling still provide an exploratory full-data view, which should not guide ML tuning. There is no fitted-transformer export for new inference data.

## Persistence and API

Approved recipes (maximum 50 steps per sheet) are stored beside the raw file as small JSON documents. Replaying from immutable data preserves row identities and dtypes across steps without a database or a second raw/cleaned file. A revision and process-signed preview token bind approval to that exact operation and sheet; stale or altered requests return 409. Apply and reset atomically replace the recipe under a single-process lock. Restarting the backend invalidates pending previews, not approved steps. The design targets the existing local single-process server, not distributed writers.

All endpoints are relative to `/api/v1/datasets/{id}/cleaning`; optional `sheet_name` selects an Excel sheet.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | (root) | Original/current summaries, bounded previews, history |
| POST | /preview | Preview operation at a revision/config; returns approval token |
| POST | /apply | Same request, token and approved=true; persist step |
| POST | /reset | Revision and approved=true; clear recipe only |
| GET | /export | CSV; partition=all (analysis), train or holdout (ML) |

Previews show up to eight rows and 30 columns, with long strings truncated for display only. CSV exports contain all cleaned rows and columns in the selected partition, without index. CSV does not retain pandas data types and may preserve spreadsheet formula-like text; use as data, not executable spreadsheet formulas. Export and replay are in memory and suited to the current upload limits. No automatic cleaning, Phase 4 work, LLM, database or new dependencies.

## Verify

Run the backend and frontend as described in the README. Upload a sample CSV, preview a missing-value operation and check the original preview is unchanged; approve, inspect the before/after metrics and history, refresh, export, then reset. For ML mode choose a target and verify the separate training/holdout CSVs. Run `uv run pytest -q`, `uv run ruff check .` in backend, and `npm run build` in frontend.
