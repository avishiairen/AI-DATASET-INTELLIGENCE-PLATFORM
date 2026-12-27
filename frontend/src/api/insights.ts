import { API_BASE_URL, apiRequest } from "./client";
import type { DatasetMetadata } from "../types/dataset";
import type { Source } from "./eda";

export type Finding = {
  evidence_id: string;
  category: string;
  severity: "High" | "Medium" | "Low";
  title: string;
  columns: string[];
  evidence: string;
  explanation: string;
  recommendation: string;
};
export type InsightReport = {
  dataset_id: string; active_sheet: string | null; source: Source; revision: string;
  training_only: boolean; row_count: number; column_count: number; missing_cells: number;
  duplicate_rows: number; quality_score: number | null; assessed_weight_percent: number;
  total_quality_issues: number; correlation_columns_analyzed: number; correlation_columns_eligible: number;
  findings: Finding[]; methodology: string; ai_available: boolean;
  ranking: "local" | "gemini"; model: string | null; warning: string | null;
};
export type ReportFormat = "html" | "zip" | "csv";

function path(dataset: DatasetMetadata, source: Source, endpoint: string, options: Record<string, string> = {}) {
  const query = new URLSearchParams({ source, ...options });
  if (dataset.active_sheet !== null) query.set("sheet_name", dataset.active_sheet);
  return `/datasets/${encodeURIComponent(dataset.dataset_id)}/${endpoint}?${query}`;
}
export const getInsights = (dataset: DatasetMetadata, source: Source) =>
  apiRequest<InsightReport>(path(dataset, source, "insights"));
export const prioritizeInsights = (dataset: DatasetMetadata, report: InsightReport) =>
  apiRequest<InsightReport>(path(dataset, report.source, "insights/prioritize"), {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ revision: report.revision, approved: true }),
  });
export async function downloadReport(dataset: DatasetMetadata, report: InsightReport, format: ReportFormat) {
  const response = await fetch(API_BASE_URL + path(dataset, report.source, "reports", {
    revision: report.revision, format,
  }));
  if (!response.ok) {
    if (response.status === 409) throw new Error("The cleaning recipe changed. Reload before exporting.");
    throw new Error("Export failed. Reload and try again.");
  }
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `${dataset.dataset_id}-${report.source}${report.training_only ? "-train" : ""}.${format}`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
