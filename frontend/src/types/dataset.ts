export type SemanticType = "numerical" | "categorical" | "datetime" | "text" | "boolean";

export type FileFormat = "csv" | "excel";

export interface ColumnSummary {
  name: string;
  position: number;
  raw_dtype: string;
  semantic_type: SemanticType;
  detection_reason: string;
  non_null_count: number;
  null_count: number;
  unique_count: number;
  sample_values: Array<string | number | boolean | null>;
}

export interface DatasetMetadata {
  dataset_id: string;
  original_filename: string;
  file_format: FileFormat;
  file_size_bytes: number;
  uploaded_at: string;
  row_count: number;
  column_count: number;
  encoding: string | NoneOrString;
  delimiter: string | NoneOrString;
  sheet_names: string[];
  active_sheet: string | NoneOrString;
  semantic_type_counts: Record<SemanticType, number>;
  columns: ColumnSummary[];
}

type NoneOrString = string | null;

export interface DatasetPreviewResponse {
  dataset_id: string;
  total_rows: number;
  offset: number;
  limit: number;
  columns: string[];
  rows: Array<Record<string, string | number | boolean | null>>;
}

export interface DatasetUploadResponse {
  dataset: DatasetMetadata;
  preview: DatasetPreviewResponse;
}

export interface DatasetListItem {
  dataset_id: string;
  original_filename: string;
  file_format: FileFormat;
  file_size_bytes: number;
  uploaded_at: string;
  row_count: number;
  column_count: number;
  active_sheet: string | null;
}

export interface HealthResponse {
  status: "ok";
  app_name: string;
  version: string;
  phase: string;
}
