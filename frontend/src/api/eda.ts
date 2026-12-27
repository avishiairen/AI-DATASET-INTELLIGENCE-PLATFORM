import { apiRequest } from "./client";
import type { DatasetMetadata, SemanticType } from "../types/dataset";

export type Source = "original" | "cleaned";
export type Method = "pearson" | "spearman";
export type EdaColumn = { name: string; kind: SemanticType; valid_count: number; distinct_count: number };
export type Overview = { source: Source; revision: string; training_only: boolean; row_count: number; columns: EdaColumn[] };
export type BoxSummary = {
  minimum: number; q1: number; median: number; q3: number; maximum: number;
  lower_whisker: number; upper_whisker: number; outlier_count: number;
};
export type Distribution = {
  column: string; kind: SemanticType; valid_count: number; excluded_count: number;
  histogram: { lower: number; upper: number; count: number }[]; box: BoxSummary | null;
  categories: { label: string; count: number }[]; other_count: number;
};
export type Correlations = { method: Method; columns: string[]; values: (number | null)[][]; counts: number[][] };
export type Vif = { complete_rows: number; values: { column: string; value: number | null; status: "ok" | "constant" | "collinear" | "insufficient_rows" }[] };
export type Relationship = {
  x: string; y: string; kind: "numeric_numeric" | "numeric_category" | "category_category";
  valid_count: number; excluded_count: number; effect_name: string; effect: number | null;
  test: { name: string; statistic: number | null; p_value: number | null; permutations: number; note: string };
  points: [number, number][]; groups: { label: string; count: number; mean: number; box: BoxSummary }[];
  numeric_column: string | null; row_labels: string[]; column_labels: string[]; contingency: number[][];
};

function path(dataset: DatasetMetadata, source: Source, action = "", revision?: string, options?: Record<string, string | string[]>) {
  const query = new URLSearchParams({ source });
  if (dataset.active_sheet !== null) query.set("sheet_name", dataset.active_sheet);
  if (revision !== undefined) query.set("revision", revision);
  for (const [key, value] of Object.entries(options ?? {})) {
    if (Array.isArray(value)) value.forEach(v => query.append(key, v));
    else query.set(key, value);
  }
  return `/datasets/${encodeURIComponent(dataset.dataset_id)}/eda${action}?${query}`;
}
export const getOverview = (dataset: DatasetMetadata, source: Source) =>
  apiRequest<Overview>(path(dataset, source));
export const getDistribution = (dataset: DatasetMetadata, source: Source, revision: string, column: string, bins: number) =>
  apiRequest<Distribution>(path(dataset, source, "/distribution", revision, { column, bins: String(bins) }));
export const getCorrelations = (dataset: DatasetMetadata, source: Source, revision: string, columns: string[], method: Method) =>
  apiRequest<Correlations>(path(dataset, source, "/correlations", revision, { columns, method }));
export const getVif = (dataset: DatasetMetadata, source: Source, revision: string, columns: string[]) =>
  apiRequest<Vif>(path(dataset, source, "/vif", revision, { columns }));
export const getRelationship = (dataset: DatasetMetadata, source: Source, revision: string, x: string, y: string, method: Method) =>
  apiRequest<Relationship>(path(dataset, source, "/relationship", revision, { x, y, method }));
