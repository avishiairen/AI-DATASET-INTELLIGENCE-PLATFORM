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

export type Severity = "Low" | "Medium" | "High";

export interface Frequency {
  value: string | number | boolean;
  count: number;
  percent: number;
}
export interface NumericProfile {
  finite_count: number;
  minimum: number;
  maximum: number;
  mean: number | null;
  median: number;
  std: number | null;
  variance: number | null;
  range: number | null;
  mode: number[];
  mode_tie_count: number;
  q1: number;
  q3: number;
  iqr: number | null;
  skewness: number | null;
  kurtosis: number | null;
  lower_whisker: number;
  upper_whisker: number;
  iqr_lower_fence: number | null;
  iqr_upper_fence: number | null;
  outlier_count: number;
  zscore_outlier_count: number;
  either_outlier_count: number;
  iqr_assessed: boolean;
  zscore_assessed: boolean;
  outlier_sample: number[];
}
export interface CategoryProfile {
  unique_categories: number;
  frequencies: Frequency[];
  other_count: number;
  most_frequent: Frequency | null;
  high_cardinality: boolean;
}
export interface DatetimeProfile {
  earliest: string | null;
  latest: string | null;
  valid_count: number;
  invalid_count: number;
  range_days: number | null;
  interpretation: string;
}
export interface TextProfile {
  average_length: number | null;
  minimum_length: number | null;
  maximum_length: number | null;
  empty_strings: number;
}
export interface ColumnProfile {
  name: string;
  position: number;
  semantic_type: SemanticType;
  raw_dtype: string;
  detection_reason: string;
  missing_count: number;
  missing_percent: number;
  null_count: number;
  empty_count: number;
  whitespace_only_count: number;
  distinct_count: number;
  constant: boolean;
  near_constant: boolean;
  dominant_percent: number;
  whitespace_count: number;
  non_finite_count: number;
  invalid_count: number;
  mixed_type_count: number;
  mixed_types: string[];
  format_variant_count: number;
  identifier_candidate: boolean;
  suspicious_count: number;
  numeric: NumericProfile | null;
  categorical: CategoryProfile | null;
  datetime: DatetimeProfile | null;
  text: TextProfile | null;
}
export interface DatasetProfile {
  dataset_id: string;
  active_sheet: string | null;
  row_count: number;
  column_count: number;
  total_cells: number;
  memory_bytes: number;
  semantic_type_counts: Record<SemanticType, number>;
  missing_cells: number;
  rows_with_missing: number;
  duplicate_rows: number;
  rows_in_duplicate_groups: number;
  constant_columns: number;
  whitespace_cells: number;
  non_finite_cells: number;
  invalid_cells: number;
  mixed_type_cells: number;
  outlier_cells: number;
  issue_count: number;
  quality_score: number | null;
  completeness: number | null;
  uniqueness: number | null;
  finite_values: number | null;
  columns: ColumnProfile[];
  column_offset: number;
  column_limit: number;
  column_matches: number;
}
export interface QualityDimension {
  name: string;
  status: "assessed" | "indicative" | "not_assessed";
  score: number | null;
  nominal_weight: number;
  effective_weight: number;
  explanation: string;
}
export interface QualityAssessment {
  dataset_id: string;
  active_sheet: string | null;
  quality_score: number | null;
  assessed_weight_percent: number;
  dimensions: QualityDimension[];
  methodology: string;
}
export interface QualityIssue {
  title: string;
  category: string;
  severity: Severity;
  affected_columns: string[];
  affected_records: number;
  affected_percent: number;
  explanation: string;
  recommended_action: string;
  recommendation_reason: string;
}
export interface IssuePage {
  dataset_id: string;
  active_sheet: string | null;
  total: number;
  offset: number;
  limit: number;
  severity_counts: Record<Severity, number>;
  issues: QualityIssue[];
}
