import type { DatasetMetadata, SemanticType } from "../../types/dataset";
import { SemanticTypeBadge, formatBytes } from "../layout/SemanticTypeBadge";

const SEMANTIC_ORDER: SemanticType[] = [
  "numerical",
  "categorical",
  "datetime",
  "text",
  "boolean",
];

interface DatasetOverviewProps {
  dataset: DatasetMetadata;
  isSwitchingSheet: boolean;
  onSelectSheet: (sheetName: string) => Promise<void>;
}

function formatDelimiterLabel(delimiter: string | null): string {
  if (!delimiter) return "—";
  if (delimiter === ",") return "Comma (,)";
  if (delimiter === ";") return "Semicolon (;)";
  if (delimiter === "\t") return "Tab (\\t)";
  if (delimiter === "|") return "Pipe (|)";
  return delimiter;
}

export function DatasetOverview({
  dataset,
  isSwitchingSheet,
  onSelectSheet,
}: DatasetOverviewProps) {
  const uploadedDate = new Date(dataset.uploaded_at).toLocaleString();

  return (
    <section className="rounded-lg border border-[#212832] bg-[#10151C] p-5">
      <div className="flex flex-col gap-4 border-b border-[#1D242E] pb-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="truncate text-lg font-semibold tracking-tight text-[#E6EDF3]">
              {dataset.original_filename}
            </h1>
            <span className="rounded border border-[#27313F] bg-[#151C25] px-2 py-0.5 font-mono text-[11px] uppercase text-[#9BA5B1]">
              {dataset.file_format}
            </span>
            <span className="font-mono text-[11px] text-[#6E7885]">
              id:{dataset.dataset_id}
            </span>
          </div>
          <p className="mt-1 text-xs text-[#7E8894]">
            Ingested {uploadedDate}
            {dataset.file_format === "csv" && (
              <>
                {" · "}Encoding{" "}
                <span className="font-mono text-[#B1BAC4]">{dataset.encoding ?? "—"}</span>
                {" · "}Delimiter{" "}
                <span className="font-mono text-[#B1BAC4]">
                  {formatDelimiterLabel(dataset.delimiter)}
                </span>
              </>
            )}
          </p>
        </div>

        {dataset.file_format === "excel" && dataset.sheet_names.length > 0 && (
          <div className="flex items-center gap-2">
            <label
              htmlFor="excel-sheet-select"
              className="text-xs font-medium text-[#8B949E]"
            >
              Worksheet
            </label>
            <select
              id="excel-sheet-select"
              value={dataset.active_sheet ?? dataset.sheet_names[0]}
              disabled={isSwitchingSheet}
              onChange={(e) => void onSelectSheet(e.target.value)}
              className="rounded-md border border-[#2A3441] bg-[#0B0F14] px-2.5 py-1.5 text-xs text-[#E6EDF3] focus:border-sky-500/60 focus:outline-none disabled:opacity-60"
            >
              {dataset.sheet_names.map((sheet) => (
                <option key={sheet} value={sheet}>
                  {sheet}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Key structural metrics */}
      <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="rounded-md border border-[#1C232D] bg-[#0D1218] px-3.5 py-2.5">
          <p className="text-[11px] uppercase tracking-wider text-[#6E7885]">Rows</p>
          <p className="mt-1 font-mono text-lg font-semibold text-[#E6EDF3]">
            {dataset.row_count.toLocaleString()}
          </p>
        </div>

        <div className="rounded-md border border-[#1C232D] bg-[#0D1218] px-3.5 py-2.5">
          <p className="text-[11px] uppercase tracking-wider text-[#6E7885]">Columns</p>
          <p className="mt-1 font-mono text-lg font-semibold text-[#E6EDF3]">
            {dataset.column_count.toLocaleString()}
          </p>
        </div>

        <div className="rounded-md border border-[#1C232D] bg-[#0D1218] px-3.5 py-2.5">
          <p className="text-[11px] uppercase tracking-wider text-[#6E7885]">File Size</p>
          <p className="mt-1 font-mono text-lg font-semibold text-[#E6EDF3]">
            {formatBytes(dataset.file_size_bytes)}
          </p>
        </div>

        <div className="rounded-md border border-[#1C232D] bg-[#0D1218] px-3.5 py-2.5">
          <p className="text-[11px] uppercase tracking-wider text-[#6E7885]">
            Total Cells
          </p>
          <p className="mt-1 font-mono text-lg font-semibold text-[#E6EDF3]">
            {(dataset.row_count * dataset.column_count).toLocaleString()}
          </p>
        </div>
      </div>

      {/* Semantic Type Breakdown */}
      <div className="mt-4 flex flex-wrap items-center gap-2.5 pt-1">
        <span className="text-xs text-[#7E8894]">Detected column types:</span>
        {SEMANTIC_ORDER.map((type) => {
          const count = dataset.semantic_type_counts[type] ?? 0;
          if (count === 0) return null;
          return (
            <div
              key={type}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#1E2530] bg-[#0D1218] px-2 py-1"
            >
              <SemanticTypeBadge type={type} />
              <span className="font-mono text-xs text-[#D2DAE2]">{count}</span>
            </div>
          );
        })}
      </div>
    </section>
  );
}
