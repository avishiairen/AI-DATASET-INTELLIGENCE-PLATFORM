import { apiRequest, API_BASE_URL } from "./client";
import type { DatasetMetadata } from "../types/dataset";

export const methods = [
  ["fill_mean", "Fill with mean"], ["fill_median", "Fill with median"],
  ["fill_mode", "Fill with mode"], ["fill_constant", "Fill with constant"],
  ["drop_missing", "Remove rows with missing values"], ["drop_duplicates", "Remove exact duplicates"],
  ["trim", "Trim whitespace"], ["lowercase", "Lowercase text"], ["uppercase", "Uppercase text"],
  ["to_number", "Convert to number"], ["to_datetime", "Convert to datetime"], ["to_text", "Convert to text"],
  ["cap_outliers", "Cap IQR outliers"], ["remove_outliers", "Remove IQR outliers"],
  ["one_hot", "One-hot encode"], ["standard_scale", "Standard scaling"], ["minmax_scale", "Min-max scaling"],
] as const;

export type Method = typeof methods[number][0];
export type Operation = { method: Method; column: string | null; value: string | null };
export type FitConfig = { mode: "analysis" | "ml"; target: string | null; train_percent: number };
export type HistoryEntry = { operation: Operation; affected_rows: number; rows_removed: number; details: string };
export type Snapshot = {
  row_count: number; column_count: number; missing_cells: number; duplicate_rows: number;
  outlier_cells: number; quality_score: number | null; assessed_weight_percent: number;
  columns: string[]; preview_columns: string[]; rows: Record<string, unknown>[];
};
type Split = { train_rows: number | null; holdout_rows: number | null };
export type CleaningState = Split & {
  recipe: { revision: string; config: FitConfig | null; history: HistoryEntry[] };
  original: Snapshot; current: Snapshot;
};
export type PreviewRequest = { revision: string; config: FitConfig; operation: Operation };
export type CleaningPreview = Split & {
  token: string; before: Snapshot; after: Snapshot; change: HistoryEntry;
};

function path(dataset: DatasetMetadata, action = "", partition?: string) {
  const params = new URLSearchParams();
  if (dataset.active_sheet !== null) params.set("sheet_name", dataset.active_sheet);
  if (partition) params.set("partition", partition);
  return `/datasets/${encodeURIComponent(dataset.dataset_id)}/cleaning${action}?${params}`;
}

function post<T>(dataset: DatasetMetadata, action: string, payload: unknown) {
  return apiRequest<T>(path(dataset, action), {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  });
}

export const getCleaning = (dataset: DatasetMetadata) => apiRequest<CleaningState>(path(dataset));
export const previewCleaning = (dataset: DatasetMetadata, request: PreviewRequest) =>
  post<CleaningPreview>(dataset, "/preview", request);
export const applyCleaning = (dataset: DatasetMetadata, request: PreviewRequest, token: string) =>
  post<CleaningState>(dataset, "/apply", { ...request, token, approved: true });
export const resetCleaning = (dataset: DatasetMetadata, revision: string) =>
  post<CleaningState>(dataset, "/reset", { revision, approved: true });

export async function exportCleaning(dataset: DatasetMetadata, partition: string) {
  const response = await fetch(API_BASE_URL + path(dataset, "/export", partition));
  if (!response.ok) throw new Error("CSV export failed. Reload the cleaning workspace and retry.");
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `${dataset.dataset_id}-${partition}-cleaned.csv`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
