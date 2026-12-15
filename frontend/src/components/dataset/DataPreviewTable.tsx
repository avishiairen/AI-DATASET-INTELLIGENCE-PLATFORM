import { ChevronLeft, ChevronRight, Loader2 } from "lucide-react";
import type { ColumnSummary, DatasetPreviewResponse } from "../../types/dataset";
import { SemanticTypeBadge } from "../layout/SemanticTypeBadge";

interface DataPreviewTableProps {
  columnsMeta: ColumnSummary[];
  preview: DatasetPreviewResponse;
  isLoading: boolean;
  onPageChange: (offset: number, limit: number) => Promise<void>;
}

export function DataPreviewTable({
  columnsMeta,
  preview,
  isLoading,
  onPageChange,
}: DataPreviewTableProps) {
  const metaMap = new Map(columnsMeta.map((col) => [col.name, col]));
  const startRow = preview.total_rows === 0 ? 0 : preview.offset + 1;
  const endRow = Math.min(preview.offset + preview.rows.length, preview.total_rows);
  const canPrev = preview.offset > 0;
  const canNext = preview.offset + preview.limit < preview.total_rows;

  return (
    <section className="overflow-hidden rounded-lg border border-[#212832] bg-[#10151C]">
      {/* Controls bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1D242E] px-4 py-3">
        <div className="flex items-center gap-2.5 text-xs text-[#8B949E]">
          <span>
            Showing rows{" "}
            <span className="font-mono text-[#E6EDF3]">
              {startRow.toLocaleString()}–{endRow.toLocaleString()}
            </span>{" "}
            of{" "}
            <span className="font-mono text-[#E6EDF3]">
              {preview.total_rows.toLocaleString()}
            </span>
          </span>
          {isLoading && <Loader2 className="h-3.5 w-3.5 animate-spin text-sky-400" />}
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 text-xs text-[#8B949E]">
            <label htmlFor="preview-page-size">Rows/page</label>
            <select
              id="preview-page-size"
              value={preview.limit}
              disabled={isLoading}
              onChange={(e) => void onPageChange(0, Number(e.target.value))}
              className="rounded border border-[#27313F] bg-[#0B0F14] px-2 py-1 font-mono text-xs text-[#E6EDF3] focus:border-sky-500/60 focus:outline-none"
            >
              <option value={50}>50</option>
              <option value={100}>100</option>
              <option value={250}>250</option>
            </select>
          </div>

          <div className="flex items-center gap-1">
            <button
              type="button"
              disabled={!canPrev || isLoading}
              onClick={() =>
                void onPageChange(Math.max(0, preview.offset - preview.limit), preview.limit)
              }
              className="inline-flex items-center gap-1 rounded border border-[#27313F] bg-[#0D1218] px-2.5 py-1 text-xs text-[#D2DAE2] transition hover:bg-[#161E29] disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              <span>Prev</span>
            </button>
            <button
              type="button"
              disabled={!canNext || isLoading}
              onClick={() => void onPageChange(preview.offset + preview.limit, preview.limit)}
              className="inline-flex items-center gap-1 rounded border border-[#27313F] bg-[#0D1218] px-2.5 py-1 text-xs text-[#D2DAE2] transition hover:bg-[#161E29] disabled:cursor-not-allowed disabled:opacity-40"
            >
              <span>Next</span>
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Scrollable Data Table */}
      <div className="max-h-[540px] overflow-auto">
        <table className="w-full border-collapse text-left text-xs">
          <thead className="sticky top-0 z-10 bg-[#141A22] shadow-[inset_0_-1px_0_#212832]">
            <tr>
              <th className="w-14 border-r border-[#1E2530] px-3 py-2.5 font-mono text-[11px] font-medium text-[#6E7885]">
                #
              </th>
              {preview.columns.map((col) => {
                const colMeta = metaMap.get(col);
                return (
                  <th
                    key={col}
                    className="min-w-[140px] max-w-[280px] border-r border-[#1E2530] px-3 py-2.5 align-top font-medium text-[#E6EDF3] last:border-r-0"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate" title={col}>
                        {col}
                      </span>
                      {colMeta && <SemanticTypeBadge type={colMeta.semantic_type} compact />}
                    </div>
                  </th>
                );
              })}
            </tr>
          </thead>

          <tbody className="divide-y divide-[#181F28]">
            {preview.rows.map((row, idx) => {
              const rowNumber = preview.offset + idx + 1;
              return (
                <tr key={rowNumber} className="hover:bg-[#141B24]/70">
                  <td className="border-r border-[#181F28] bg-[#0D1218]/60 px-3 py-2 font-mono text-[11px] text-[#6E7885]">
                    {rowNumber}
                  </td>
                  {preview.columns.map((col) => {
                    const value = row[col];
                    const colMeta = metaMap.get(col);
                    const isNumeric = colMeta?.semantic_type === "numerical";
                    return (
                      <td
                        key={col}
                        className={`max-w-[280px] truncate border-r border-[#181F28] px-3 py-2 last:border-r-0 ${
                          isNumeric ? "text-right font-mono" : "text-left"
                        }`}
                        title={value === null || value === undefined ? "NULL" : String(value)}
                      >
                        {value === null || value === undefined ? (
                          <span className="rounded bg-[#1A212B] px-1.5 py-0.5 font-mono text-[10px] text-[#68727E]">
                            NULL
                          </span>
                        ) : typeof value === "boolean" ? (
                          <span className="font-mono text-violet-300">
                            {value ? "true" : "false"}
                          </span>
                        ) : (
                          <span className="text-[#D2DAE2]">{String(value)}</span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
