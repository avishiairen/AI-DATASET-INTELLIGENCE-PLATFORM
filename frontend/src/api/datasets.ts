import { apiRequest } from "./client";
import type {
  DatasetListItem,
  DatasetMetadata,
  DatasetProfile,
  IssuePage,
  QualityAssessment,
  SemanticType,
  Severity,
  DatasetPreviewResponse,
  DatasetUploadResponse,
  HealthResponse,
} from "../types/dataset";

export function checkHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health");
}

export function uploadDataset(
  file: File,
  options?: { sheetName?: string; previewLimit?: number },
): Promise<DatasetUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);
  if (options?.sheetName?.trim()) {
    formData.append("sheet_name", options.sheetName.trim());
  }

  const limitParam = options?.previewLimit ?? 100;
  return apiRequest<DatasetUploadResponse>(
    `/datasets/upload?preview_limit=${encodeURIComponent(limitParam)}`,
    {
      method: "POST",
      body: formData,
    },
  );
}

export function listDatasets(): Promise<DatasetListItem[]> {
  return apiRequest<DatasetListItem[]>("/datasets");
}

export function getDataset(datasetId: string): Promise<DatasetMetadata> {
  return apiRequest<DatasetMetadata>(`/datasets/${encodeURIComponent(datasetId)}`);
}

export function getDatasetPreview(
  datasetId: string,
  offset = 0,
  limit = 100,
): Promise<DatasetPreviewResponse> {
  const params = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  });
  return apiRequest<DatasetPreviewResponse>(
    `/datasets/${encodeURIComponent(datasetId)}/preview?${params.toString()}`,
  );
}

export function selectExcelSheet(
  datasetId: string,
  sheetName: string,
  previewLimit = 100,
): Promise<DatasetUploadResponse> {
  return apiRequest<DatasetUploadResponse>(
    `/datasets/${encodeURIComponent(datasetId)}/sheet?preview_limit=${encodeURIComponent(previewLimit)}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sheet_name: sheetName }),
    },
  );
}

function profilePath(datasetId: string, endpoint: string, sheet?: string | null, query?: URLSearchParams) {
  const params = query ?? new URLSearchParams();
  if (sheet) params.set("sheet_name", sheet);
  return `/datasets/${encodeURIComponent(datasetId)}/${endpoint}?${params.toString()}`;
}

export function getDatasetProfile(datasetId: string, sheet: string | null, options: {
  offset?: number; limit?: number; search?: string; type?: SemanticType | ""; missing?: boolean;
} = {}, signal?: AbortSignal): Promise<DatasetProfile> {
  const query = new URLSearchParams({ offset: String(options.offset ?? 0), limit: String(options.limit ?? 20) });
  if (options.search) query.set("search", options.search);
  if (options.type) query.set("semantic_type", options.type);
  if (options.missing) query.set("missing_only", "true");
  return apiRequest<DatasetProfile>(profilePath(datasetId, "profile", sheet, query), { signal });
}

export function getDatasetQuality(datasetId: string, sheet: string | null, signal?: AbortSignal): Promise<QualityAssessment> {
  return apiRequest<QualityAssessment>(profilePath(datasetId, "quality", sheet), { signal });
}

export function getDatasetIssues(datasetId: string, sheet: string | null, offset = 0, severity?: Severity | "", signal?: AbortSignal): Promise<IssuePage> {
  const query = new URLSearchParams({ offset: String(offset), limit: "10" });
  if (severity) query.set("severity", severity);
  return apiRequest<IssuePage>(profilePath(datasetId, "issues", sheet, query), { signal });
}
