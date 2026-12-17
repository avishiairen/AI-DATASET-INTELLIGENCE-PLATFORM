import { apiRequest } from "./client";
import type {
  DatasetListItem,
  DatasetMetadata,
  DatasetProfile,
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

export function getDatasetProfile(datasetId: string): Promise<DatasetProfile> {
  return apiRequest<DatasetProfile>(`/datasets/${encodeURIComponent(datasetId)}/profile`);
}
