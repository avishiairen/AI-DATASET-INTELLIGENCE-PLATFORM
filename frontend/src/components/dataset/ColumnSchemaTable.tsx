import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import type { ColumnSummary, SemanticType } from "../../types/dataset";
import { SemanticTypeBadge } from "../layout/SemanticTypeBadge";

interface ColumnSchemaTableProps {
  columns: ColumnSummary[];
  totalRows: number;
}

export function ColumnSchemaTable({ columns, totalRows }: ColumnSchemaTableProps) {
  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState<SemanticType | "all">("all");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return columns.filter((col) => {
      const matchesType = typeFilter === "all" || col.semantic_type === typeFilter;
      const matchesQuery =
        !q ||
        col.name.toLowerCase().includes(q) ||
        col.raw_dtype.toLowerCase().includes(q) ||
        col.detection_reason.toLowerCase().includes(q);
      return matchesType && matchesQuery;
    });
  }, [columns, query, typeFilter]);

  return (
    <section className="overflow-hidden rounded-lg border border-[#212832] bg-[#10151C]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1D242E] px-4 py-3">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#6E7885]" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter columns by name or dtype..."
            className="w-full rounded-md border border-[#27313F] bg-[#0B0F14] py-1.5 pl-8 pr-3 text-xs text-[#E6EDF3] placeholder-[#5F6975] focus:border-sky-500/60 focus:outline-none"
          />
        </div>

        <div className="flex items-center gap-2 text-xs">
          <label htmlFor="schema-type-filter" className="text-[#8B949E]">
            Type
          </label>
          <select
            id="schema-type-filter"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value as SemanticType | "all")}
            className="rounded-md border border-[#27313F] bg-[#0B0F14] px-2.5 py-1.5 text-xs text-[#E6EDF3] focus:border-sky-500/60 focus:outline-none"
          >
            <option value="all">All ({columns.length})</option>
            <option value="numerical">Numerical</option>
            <option value="categorical">Categorical</option>
            <option value="datetime">Datetime</option>
            <option value="text">Text</option>
            <option value="boolean">Boolean</option>
          </select>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-xs">
          <thead className="bg-[#141A22] text-[11px] uppercase tracking-wider text-[#7E8894]">
            <tr className="border-b border-[#212832]">
              <th className="px-4 py-2.5 font-mono">#</th>
              <th className="px-4 py-2.5">Column</th>
              <th className="px-4 py-2.5">Semantic Type</th>
              <th className="px-4 py-2.5">Raw Dtype</th>
              <th className="px-4 py-2.5 text-right">Non-Null</th>
              <th className="px-4 py-2.5 text-right">Null</th>
              <th className="px-4 py-2.5 text-right">Unique</th>
              <th className="px-4 py-2.5">Sample Values</th>
              <th className="px-4 py-2.5">Detection Rationale</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-[#181F28]">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={9} className="px-4 py-8 text-center text-xs text-[#7E8894]">
                  No columns match the current filter.
                </td>
              </tr>
            ) : (
              filtered.map((col) => {
                const nullPct =
                  totalRows > 0 ? ((col.null_count / totalRows) * 100).toFixed(1) : "0.0";
                return (
                  <tr key={`${col.position}-${col.name}`} className="hover:bg-[#141B24]/70">
                    <td className="px-4 py-2.5 font-mono text-[#6E7885]">
                      {col.position + 1}
                    </td>
                    <td className="px-4 py-2.5 font-medium text-[#E6EDF3]">{col.name}</td>
                    <td className="px-4 py-2.5">
                      <SemanticTypeBadge type={col.semantic_type} />
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[#9BA5B1]">{col.raw_dtype}</td>
                    <td className="px-4 py-2.5 text-right font-mono text-[#D2DAE2]">
                      {col.non_null_count.toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono">
                      <span
                        className={
                          col.null_count > 0 ? "text-amber-300" : "text-[#6E7885]"
                        }
                      >
                        {col.null_count.toLocaleString()} ({nullPct}%)
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono text-[#D2DAE2]">
                      {col.unique_count.toLocaleString()}
                    </td>
                    <td className="max-w-[260px] px-4 py-2.5">
                      <div className="flex flex-wrap gap-1">
                        {col.sample_values.length === 0 ? (
                          <span className="font-mono text-[11px] text-[#68727E]">—</span>
                        ) : (
                          col.sample_values.map((sample, sIdx) => (
                            <span
                              key={sIdx}
                              className="max-w-[130px] truncate rounded border border-[#222B37] bg-[#0D1218] px-1.5 py-0.5 font-mono text-[11px] text-[#B1BAC4]"
                              title={String(sample)}
                            >
                              {String(sample)}
                            </span>
                          ))
                        )}
                      </div>
                    </td>
                    <td className="max-w-[260px] px-4 py-2.5 text-[#8B949E]">
                      {col.detection_reason}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
