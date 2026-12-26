# Phase 4 — Exploratory analysis and statistical relationships

Open an uploaded dataset and use **Exploratory Analysis** for column distributions or **Relationships** for correlation, VIF and paired analysis. Choose original data or the current approved cleaned recipe. Data and recipe remain unchanged. In ML mode both sources are explicitly restricted to training rows; the holdout is never included in these endpoints. Phase 1/2 exploratory views remain full-data views.

## Analysis

- Numerical distributions: finite values only; histogram with 5–50 bins, Tukey box plot and IQR outlier count. Categories, text and dates show up to 15 observed values and a combined remainder. Null, blank and whitespace-only text are excluded; literal "N/A" and "Unknown" remain categories.
- Pearson (linear) and Spearman (average tied ranks) correlation: each pair uses its own complete finite rows and reports that count. Constant or fewer than three complete observations are undefined. Choose at most 20 numerical columns.
- VIF: complete finite cases across selected columns, centered/scaled auxiliary least squares (intercept accounted for), 1/(1−R²). Requires more complete rows than selected columns. Constant and perfectly/near-perfectly collinear columns are explicitly flagged; no invented finite VIF. VIF >5 is an investigation heuristic, not an automatic removal rule.
- Numeric/numeric: effect is Pearson or Spearman correlation; scatter display uses up to 500 deterministically sampled complete pairs (effect uses all pairs).
- Numeric/category: grouped counts, means and box plots on a common axis. Two groups use Welch's t statistic, more groups use one-way ANOVA's F statistic. Eta squared describes the in-sample fraction of variability between groups. At least two observations per group are needed for inference.
- Category/category: observed contingency table, chi-square statistic and Cramer's V. Each discrete column must have at most 20 observed categories; no silent collapsing in the test. Datetime relationship testing is out of scope.

## Inference and limitations

P-values are **Monte Carlo permutation p-values**, not classical parametric t/F/chi-square-distribution p-values. They use 999 fixed-seed label permutations under the null of exchangeable independent observations and the plus-one correction. The selected statistic is two-sided for correlation and Welch t, upper-tailed for F and chi-square. This avoids assuming a specific parametric distribution and adding a statistical dependency. Label exchangeability is not guaranteed for clustered, paired, temporal, or heteroscedastic observations; those require appropriate study-specific tests. The procedure does not adjust for multiple comparisons. Above 10,000 complete rows the effect/statistic still use the complete data, but p-values are not computed. Undefined statistics and small groups are not reported as significance. Correlation/association is not causation. Strength labels are descriptive heuristics, not universal thresholds.

Numeric-looking text is not silently converted by EDA; use the explicit Phase 3 type conversion if needed. Numerical identifiers and numeric category codes should be excluded from correlations or converted explicitly. No new frontend chart library, backend dependency, database, ML training or LLM.

## API

All GET endpoints are under `/api/v1/datasets/{id}/eda`. Use `source=original|cleaned` and optional `sheet_name`. The overview returns the current cleaning revision; pass it to analysis endpoints to reject stale requests with HTTP 409.

| Path | Parameters |
| --- | --- |
| (root) | Source, sheet; columns, row counts, revision, training-only flag |
| /distribution | column, bins (5–50) |
| /correlations | repeated columns, method=pearson or spearman |
| /vif | repeated columns |
| /relationship | x, y, method |

Run the backend and frontend as in the README. Upload a CSV with numerical and categorical columns, analyze a column and a pair, and compare original vs approved cleaned data. Verify training-only mode following Phase 3. Run `uv run pytest -q`, `uv run ruff check .`, and `npm run build`.
