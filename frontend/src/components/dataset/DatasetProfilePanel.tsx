import { useEffect, useState } from "react";
import { AlertCircle, Loader2 } from "lucide-react";
import { getDatasetProfile } from "../../api/datasets";
import type { DatasetMetadata, DatasetProfile } from "../../types/dataset";

const number = (value: number | null) =>
  value === null ? "—" : value.toLocaleString(undefined, { maximumFractionDigits: 2 });

export function DatasetProfilePanel({ dataset }: { dataset: DatasetMetadata }) {
  const [profile, setProfile] = useState<DatasetProfile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    setProfile(null);
    setError(null);
    getDatasetProfile(dataset.dataset_id).then(
      (result) => { if (active) setProfile(result); },
      (err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Unable to profile dataset.");
      },
    );
    return () => { active = false; };
  }, [dataset.dataset_id, dataset.active_sheet, attempt]);

  if (error) return (
    <div role="alert" className="flex items-center gap-3 rounded-md border border-rose-500/35 p-4 text-sm text-rose-200">
      <AlertCircle className="h-4 w-4" /> {error}
      <button className="ml-auto rounded border border-rose-500/40 px-3 py-1" onClick={() => setAttempt((n) => n + 1)}>Retry</button>
    </div>
  );
  if (!profile) return (
    <div role="status" className="flex items-center justify-center gap-2 py-16 text-sm text-[#8B949E]">
      <Loader2 className="h-4 w-4 animate-spin text-sky-400" /> Profiling full dataset…
    </div>
  );

  const metrics = [
    ["Missing cells", profile.missing_cells],
    ["Duplicate rows", profile.duplicate_rows],
    ["Constant columns", profile.constant_columns],
    ["Padded strings", profile.whitespace_cells],
    ["Non-finite cells", profile.non_finite_cells],
  ] as const;

  return (
    <section className="space-y-4" aria-label="Dataset quality profile">
      <div className="rounded-lg border border-[#263242] bg-[#101720] p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold">Dataset quality</h2>
            <p className="mt-1 text-xs text-[#8B949E]">Full active sheet · {number(profile.row_count)} rows</p>
          </div>
          <div className="text-right">
            <span className="font-mono text-3xl font-semibold text-sky-300">{number(profile.quality_score)}</span>
            <span className="ml-1 text-xs text-[#8B949E]">/ 100</span>
          </div>
        </div>
        <div className="mt-5 grid gap-4 sm:grid-cols-3">
          {([
            ["Completeness", profile.completeness, "60% weight"],
            ["Row uniqueness", profile.uniqueness, "25% weight"],
            ["No numeric infinities", profile.finite_values, "15% weight"],
          ] as const).map(([label, value, weight]) => (
            <div key={label}>
              <div className="flex justify-between gap-2 text-xs"><span>{label}</span><span className="font-mono">{number(value)}%</span></div>
              <div className="mt-2 h-1.5 overflow-hidden rounded bg-[#263242]"><div className="h-full rounded bg-sky-400" style={{ width: `${value}%` }} /></div>
              <p className="mt-1 text-[11px] text-[#8B949E]">{weight}</p>
            </div>
          ))}
        </div>
        <p className="mt-4 text-xs text-[#8B949E]">Heuristic score, not a measure of factual accuracy or model readiness.</p>
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        {metrics.map(([label, value]) => (
          <div key={label} className="rounded-lg border border-[#263242] bg-[#101720] p-3">
            <p className="text-xs text-[#9BA5B1]">{label}</p>
            <p className={`mt-2 font-mono text-xl font-medium ${value ? "text-amber-300" : "text-emerald-300"}`}>{number(value)}</p>
          </div>
        ))}
      </div>
      <div className="overflow-hidden rounded-lg border border-[#263242] bg-[#101720]">
        <div className="px-4 py-3">
          <h3 className="text-sm font-semibold">Column diagnostics</h3>
          <p className="mt-1 text-xs text-[#8B949E]">Potential issues only. Outliers and constant columns may be valid; no data has been changed.</p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full whitespace-nowrap text-left text-xs">
            <thead className="border-y border-[#263242] bg-[#151D27] text-[#9BA5B1]">
              <tr>{["Column", "Missing", "Distinct", "Constant", "Padded", "Non-finite", "Mean", "Median", "IQR outliers"].map(label => <th key={label} className="px-4 py-3 font-medium">{label}</th>)}</tr>
            </thead>
            <tbody>{profile.columns.map((column, index) => (
              <tr key={index} className="border-b border-[#212832] last:border-0">
                <th scope="row" className="px-4 py-3 font-medium">{column.name}</th>
                <td className="px-4 py-3 font-mono">{number(column.missing_count)} ({number(column.missing_percent)}%)</td>
                <td className="px-4 py-3 font-mono">{number(column.distinct_count)}</td>
                <td className="px-4 py-3">{column.constant ? "Yes" : "No"}</td>
                <td className="px-4 py-3 font-mono">{number(column.whitespace_count)}</td>
                <td className="px-4 py-3 font-mono">{number(column.non_finite_count)}</td>
                <td className="px-4 py-3 font-mono">{number(column.numeric?.mean ?? null)}</td>
                <td className="px-4 py-3 font-mono">{number(column.numeric?.median ?? null)}</td>
                <td className="px-4 py-3 font-mono">{number(column.numeric?.outlier_count ?? null)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        <p className="border-t border-[#263242] px-4 py-3 text-xs text-[#8B949E]">Outlier rule: 1.5 × IQR on finite numeric values (at least four values and positive IQR). Missing includes null and blank strings. Duplicates count rows beyond their first occurrence.</p>
      </div>
    </section>
  );
}
