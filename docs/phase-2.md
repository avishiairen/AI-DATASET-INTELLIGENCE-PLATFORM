# Phase 2: Data profiling and quality

## Architecture and workflow

The existing FastAPI routes, Pandas ingestion, raw archives and React workspace remain intact. Upload opens the profiling tab automatically. The first profile/quality/issues request computes all three from the entire selected worksheet, then caches the validated Pydantic bundle beside the dataset manifest. Cache keys include the engine version, active sheet, raw filename, file size and modification time. Atomic cache writes and a bounded per-process lock pool avoid duplicate computation within one backend worker. A corrupted cache is recomputed. Raw files are never changed. A separate cache is retained per sheet. Phase 1 storage stays local; no database or cleaning is required.

The semantic type is inferred (not a contract). Profiling uses non-missing values, including a conservative 80% numerical-string rule and short-token category inference. These profiling labels can differ from the initial schema detection, which displays its original inference reason. An identifier candidate requires a key-like column name and at least 98% distinct non-missing values (minimum three observations).

## Statistics and conventions

- Dataset overview: exact row, column, total-cell and deep DataFrame memory estimates (including index; not on-disk size); semantic-type counts, row missingness and duplicate analysis. Duplicates are exact pandas row equality after ingestion; excess copies exclude the first row in each group. They are not proven duplicate business events.
- Missingness: nulls, empty and whitespace-only strings. CSV/Excel parsing preserves literal tokens like Unknown, N/A and NA. The reader interprets empty physical cells as null (not a way to distinguish explicit quoted empty strings from absent fields). Wholly blank CSV lines and trailing blank Excel rows may be omitted by the parser. Legitimate sentinel categories are not automatically missing.
- Numeric stats: finite values only, linear quartiles, sample standard deviation/variance (ddof=1), bias-adjusted sample skewness and excess kurtosis via Pandas, up to five tied repeated modes (no mode reported if all values are unique). Undefined/overflowed stats become null. Calculations use float64 and scaled moments; very large integers may lose precision, so this is not suitable for exact identifier or financial decimal calculations.
- IQR: flag values strictly beyond Q1−1.5×IQR or Q3+1.5×IQR with at least four finite observations. IQR=0 can legitimately flag values outside the collapsed fences; constant arrays flag none. Whiskers are observed finite values within the fences. Z-score flags absolute z >3 using population standard deviation with at least three finite observations and positive standard deviation. Report both and the union without double counting; identifier candidates are excluded from the overall anomaly count. Outliers are not errors. Box plots show up to 20 IQR points, and overlapping ones may coincide.
- Categorical/boolean: exact distinct count, top 15 frequencies among non-missing values, most frequent category and aggregate other count. Long labels display at most 200 characters plus ellipsis. High cardinality: >50 categories or ≥20 and ≥50% distinct. Not a quality defect.
- Datetime: valid/invalid inferred dates, earliest/latest timestamps and elapsed days. Offset-aware dates normalised to UTC, naive dates treated as UTC; ambiguous strings use month-first parsing, not a verified date format.
- Text: non-missing string lengths; empty-string count separate. Constant means one distinct non-missing value; near-constant means at least 20 non-missing rows, >1 distinct value and dominant share ≥95%. Type mixtures, whitespace/case variants, placeholder-like labels and inferred-type failures are review signals rather than domain errors.

Pandas and NumPy provide the required statistics; SciPy and Statsmodels would not add value for these descriptive calculations and are not required.

## Quality assessment

| Dimension | Nominal weight | Computation | Included in overall? |
|---|---:|---|---|
| Completeness | 35 | Non-missing / all cells | Yes when cells exist |
| Uniqueness | 20 | 1 − excess exact duplicate rows / rows | Indicative, no verified business key |
| Validity | 25 | Finite / non-missing native numerical observations | Yes if numeric observations exist; domain constraints unknown |
| Consistency | 10 | Unpadded / non-missing string values | Indicative; intended formatting unknown |
| Anomaly assessment | 10 | Non-flagged / finite assessable non-identifier values | Indicative; extremes may be valid |

The overall score is the weighted mean of **assessed** dimensions only, with weights renormalized to 100%. Assessed weight coverage is their nominal sum (typically 35% or 60%). No denominator produces null and a not_assessed state. Score percentages use unrounded rates before final rounding. The score is structural, not factual accuracy, a validation guarantee or fitness for training. Repetition, unusual values and low variation do not reduce the score solely because they were observed.

Issues have a severity, category, affected columns, exact count/percentage of dataset rows, explanation, suggested action and reason. Missingness/type failures use severity thresholds of ≥25% high, ≥5% medium, otherwise low; conservative review-only flags are low, exact duplicate rows medium. Percentages use all dataset rows as denominator; issues overlap and must not be added together.

## API

All paths are below /api/v1/datasets/{id}.

- GET /profile: summary + paginated column diagnostics. Parameters: offset, limit (1–200, default 100), semantic_type, search, missing_only, sheet_name (optional).
- GET /quality: quality score, coverage, dimension status/rate/weights and methodology. Optional sheet_name.
- GET /issues: paginated quality issues, total and severity counts. Parameters: offset, limit (1–200, default 50), severity (Low, Medium, High) and sheet_name.

All three derive from a common persisted bundle. Invalid sheet names, nonexistent datasets and invalid query types receive structured or FastAPI validation errors. The local cache assumes immutable raw assets; multiple workers may race on a cold cache but writes are atomic. Cache files include aggregate/category labels and should be protected consistently with the raw data.

## Run and verify

From repo root:

1. In backend: `uv sync`, then `uv run uvicorn app.main:app --reload --port 8000`.
2. In frontend: `npm ci`, then `npm run dev`. Open http://localhost:5173.
3. Upload sample_data/customer_transactions.csv. Expect eight rows, seven columns, two missing cells and zero exact duplicate rows. Inspect order_amount and order_date.
4. Verify filter/pagination, expanded columns, issue severity filters and the quality breakdown. Upload a multi-sheet Excel file and switch between sheets to verify each cached profile.
5. Backend: `uv run pytest -v`, `uv run ruff check .`. Frontend: `npm run build`.

The UI uses native accessible summary bars, expandable panels and box plots based on backend values, avoiding a new charting dependency. Plotly interactive zoom/hover traces can be added when dependency installation and browser verification are available; current plots use native title tooltips and displayed summaries. No external chart services receive data. No deployment is configured by this phase.

## Deferred

Phase 3 will introduce explicit previewable cleaning/preprocessing operations and versioned transformed outputs without modifying raw archives. PostgreSQL can be considered when deployment requirements justify it; LLM analysis and exports are later phases. For very large uploaded files, the in-memory pandas approach needs resource monitoring/streaming or background jobs; row-level outlier vectors are intentionally not returned. The existing upload size limit is 50 MB; compressed Excel can expand in memory. No authorization or multi-tenant controls are added by this phase.
