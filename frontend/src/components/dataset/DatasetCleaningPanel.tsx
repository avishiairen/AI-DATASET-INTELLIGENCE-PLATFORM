import { useEffect, useState } from "react";
import { AlertCircle, Check, Download, Loader2, RotateCcw } from "lucide-react";
import {
  applyCleaning, exportCleaning, getCleaning, methods, previewCleaning, resetCleaning,
  type CleaningPreview, type CleaningState, type FitConfig, type Method,
  type PreviewRequest, type Snapshot,
} from "../../api/cleaning";
import type { DatasetMetadata } from "../../types/dataset";

const panel = "rounded-lg border border-[#26303C] bg-[#0E141C] p-4";
const field = "w-full rounded-md border border-[#303C4A] bg-[#101720] px-3 py-2 text-xs text-[#E6EDF3]";
const button = "inline-flex items-center justify-center gap-2 rounded-md border border-[#303C4A] px-3 py-2 text-xs font-medium text-[#B9C5D2] hover:bg-[#1B2633] disabled:opacity-40";
const primary = button + " border-sky-500/50 bg-sky-500/15 text-sky-200 hover:bg-sky-500/25";
const defaultConfig: FitConfig = { mode: "analysis", target: null, train_percent: 80 };
const rowRemoval = new Set<Method>(["drop_missing", "drop_duplicates", "remove_outliers"]);
const format = (n: number | null) => n === null ? "Not assessed" : n.toLocaleString(undefined, { maximumFractionDigits: 2 });
const methodLabel = (method: Method) => methods.find(([key]) => key === method)?.[1] ?? method;

function PreviewTable({ title, data }: { title: string; data: Snapshot }) {
  return <div className="min-w-0 space-y-2">
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <h4 className="text-xs font-semibold text-[#D2DAE2]">{title}</h4>
      <span className="text-[11px] text-[#8B949E]">Showing {data.rows.length} of {format(data.row_count)} rows · {data.preview_columns.length} of {data.column_count} columns</span>
    </div>
    <div className="overflow-x-auto rounded-md border border-[#26303C]">
      <table className="w-full whitespace-nowrap text-left text-xs">
        <thead className="bg-[#18212C] text-[#AAB7C4]"><tr>{data.preview_columns.map(c => <th key={c} className="px-3 py-2 font-medium">{c}</th>)}</tr></thead>
        <tbody>{data.rows.map((r, i) => <tr key={i} className="border-t border-[#26303C]">
          {data.preview_columns.map(c => <td key={c} className="max-w-48 truncate px-3 py-2" title={String(r[c] ?? "")}>
            {r[c] === null || r[c] === undefined ? <span className="italic text-[#788595]">null</span> : String(r[c])}
          </td>)}
        </tr>)}</tbody>
      </table>
    </div>
  </div>;
}

function Comparison({ before, after, proposed }: { before: Snapshot; after: Snapshot; proposed: boolean }) {
  const metrics: [string, number | null, number | null][] = [
    ["Rows", before.row_count, after.row_count], ["Columns", before.column_count, after.column_count],
    ["Missing cells", before.missing_cells, after.missing_cells], ["Exact duplicates", before.duplicate_rows, after.duplicate_rows],
    ["Outlier cells", before.outlier_cells, after.outlier_cells], ["Quality score", before.quality_score, after.quality_score],
  ];
  return <section className={panel + " space-y-4"}>
    <div><h3 className="text-sm font-semibold">{proposed ? "Proposed transformation" : "Original vs. cleaned"}</h3>
      <p className="mt-1 text-xs text-[#8B949E]">Computed by the Phase 2 profiling engine. Changes in score are not proof of better data; assessed weight {format(before.assessed_weight_percent)}% → {format(after.assessed_weight_percent)}%.</p></div>
    <div className="grid grid-cols-2 gap-2 md:grid-cols-3 xl:grid-cols-6">
      {metrics.map(([label, a, b]) => <div key={label} className="rounded-md border border-[#26303C] bg-[#111923] p-3">
        <p className="text-[11px] text-[#8B949E]">{label}</p>
        <p className="mt-1 text-sm font-semibold tabular-nums">{format(a)} <span className="text-[#697687]">→</span> {format(b)}</p>
      </div>)}
    </div>
    <div className="grid min-w-0 gap-4 xl:grid-cols-2">
      <PreviewTable title={proposed ? "Before this step" : "Original"} data={before} />
      <PreviewTable title={proposed ? "After this step (not saved)" : "Current cleaned data"} data={after} />
    </div>
  </section>;
}

export function DatasetCleaningPanel({ dataset }: { dataset: DatasetMetadata }) {
  const [state, setState] = useState<CleaningState | null>(null);
  const [config, setConfig] = useState<FitConfig>(defaultConfig);
  const [method, setMethod] = useState<Method>("fill_median");
  const [column, setColumn] = useState("");
  const [value, setValue] = useState("");
  const [preview, setPreview] = useState<{ request: PreviewRequest; result: CleaningPreview } | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    setBusy(true);
    setError("");
    setPreview(null);
    getCleaning(dataset).then(data => {
      if (!active) return;
      setState(data);
      setConfig(data.recipe.config ?? defaultConfig);
      setColumn(data.current.columns.find(c => c !== data.recipe.config?.target) ?? "");
      if (data.recipe.config?.mode === "ml") setMethod("fill_median");
    }).catch(err => { if (active) setError(String(err.message ?? err)); })
      .finally(() => { if (active) setBusy(false); });
    return () => { active = false; };
  }, [dataset, reload]);

  async function run(work: () => Promise<void>) {
    setBusy(true); setError("");
    try { await work(); } catch (err) { setError(err instanceof Error ? err.message : "Operation failed."); }
    finally { setBusy(false); }
  }
  function editConfig(next: FitConfig) {
    setConfig(next); setPreview(null);
    if (next.mode === "ml" && rowRemoval.has(method)) setMethod("fill_median");
    if (column === next.target) setColumn(state?.current.columns.find(c => c !== next.target) ?? "");
  }
  if (!state) return <section className={panel}>{busy ? <p className="flex items-center gap-2 text-xs"><Loader2 className="h-4 w-4 animate-spin" /> Loading cleaning workspace…</p>
    : <div className="space-y-2"><p role="alert" className="text-xs text-rose-300">{error}</p><button className={button} onClick={() => setReload(n => n + 1)}>Retry</button></div>}</section>;

  const locked = state.recipe.config !== null;
  const noColumn = method === "drop_duplicates";
  const needsValue = method === "fill_constant" || method === "to_datetime";
  const valid = (config.mode === "analysis" || !!config.target) && (noColumn || !!column) && (!needsValue || !!value.trim());
  const split = preview?.result ?? state;

  return <div className="space-y-4">
    <section className={panel + " space-y-3"}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><h2 className="text-base font-semibold">Data cleaning & preprocessing</h2>
          <p className="mt-1 text-xs text-[#8B949E]">Preview each transformation, then approve it. Your original upload and Phase 2 profile stay unchanged.</p></div>
        <div className="flex flex-wrap gap-2">
          <button disabled={busy || !state.recipe.history.length} className={button} onClick={() => {
            if (!window.confirm("Reset all approved transformations for this dataset sheet?")) return;
            void run(async () => { const data = await resetCleaning(dataset, state.recipe.revision); setState(data); setConfig(defaultConfig); setMethod("fill_median"); setColumn(data.current.columns[0] ?? ""); setPreview(null); });
          }}><RotateCcw className="h-3.5 w-3.5" /> Reset</button>
          {(state.recipe.config?.mode === "ml" ? ["train", "holdout"] : ["all"]).map(partition =>
            <button key={partition} className={button} disabled={busy || !state.recipe.history.length} onClick={() => void run(() => exportCleaning(dataset, partition))}>
              <Download className="h-3.5 w-3.5" /> {partition === "all" ? "Cleaned CSV" : partition === "train" ? "Training CSV" : "Holdout CSV"}
            </button>)}
        </div>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="space-y-1 text-xs text-[#AAB7C4]">Fitting mode<select className={field} disabled={busy || locked} value={config.mode} onChange={e => editConfig({ ...defaultConfig, mode: e.target.value as FitConfig["mode"] })}>
          <option value="analysis">Exploratory analysis (all rows)</option><option value="ml">ML (train / holdout)</option></select></label>
        {config.mode === "ml" && <>
          <label className="space-y-1 text-xs text-[#AAB7C4]">Target column<select className={field} disabled={busy || locked} value={config.target ?? ""} onChange={e => editConfig({ ...config, target: e.target.value || null })}>
            <option value="">Select target</option>{state.original.columns.map(c => <option key={c}>{c}</option>)}</select></label>
          <label className="space-y-1 text-xs text-[#AAB7C4]">Training share (feature groups)<select className={field} disabled={busy || locked} value={config.train_percent} onChange={e => editConfig({ ...config, train_percent: Number(e.target.value) })}>
            {[50, 60, 70, 80, 90].map(n => <option key={n} value={n}>{n}%</option>)}</select></label>
        </>}
      </div>
      <p className="text-xs leading-relaxed text-[#8B949E]">{config.mode === "ml"
        ? "Learned statistics use training rows only. Exact feature duplicates stay in the same partition; the target and holdout rows are protected. Previews and quality comparisons are training-only. Row removal is disabled."
        : "Exploratory fitting uses all rows. Do not use this mode to fit transformations for ML evaluation."} {locked && "Reset to change fitting mode."}</p>
      {split.train_rows !== null && <p className="text-xs text-sky-200">{format(split.train_rows)} training rows · {format(split.holdout_rows)} holdout rows</p>}
    </section>

    <section className={panel + " space-y-3"}>
      <h3 className="text-sm font-semibold">Add transformation</h3>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <label className="space-y-1 text-xs text-[#AAB7C4]">Operation<select className={field} disabled={busy} value={method} onChange={e => { setMethod(e.target.value as Method); setValue(""); setPreview(null); }}>
          {methods.filter(([key]) => config.mode !== "ml" || !rowRemoval.has(key)).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        {!noColumn && <label className="space-y-1 text-xs text-[#AAB7C4]">Column<select className={field} disabled={busy} value={column} onChange={e => { setColumn(e.target.value); setPreview(null); }}>
          <option value="">Select column</option>{state.current.columns.filter(c => c !== config.target).map(c => <option key={c}>{c}</option>)}</select></label>}
        {needsValue && <label className="space-y-1 text-xs text-[#AAB7C4]">{method === "to_datetime" ? "Date format" : "Constant value"}
          <input className={field} disabled={busy} value={value} placeholder={method === "to_datetime" ? "%Y-%m-%d" : "Value"} onChange={e => { setValue(e.target.value); setPreview(null); }} /></label>}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <button className={primary} disabled={busy || !valid} onClick={() => void run(async () => {
          setPreview(null);
          const request: PreviewRequest = { revision: state.recipe.revision, config, operation: { method, column: noColumn ? null : column, value: needsValue ? value : null } };
          const result = await previewCleaning(dataset, request); setPreview({ request, result });
        })}>{busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null} Preview transformation</button>
        {preview && <>
          <button className={primary} disabled={busy} onClick={() => void run(async () => {
            const data = await applyCleaning(dataset, preview.request, preview.result.token);
            setState(data); setPreview(null);
            if (!data.current.columns.includes(column)) setColumn(data.current.columns.find(c => c !== config.target) ?? "");
          })}><Check className="h-3.5 w-3.5" /> Approve & apply</button>
          <button className={button} disabled={busy} onClick={() => setPreview(null)}>Discard preview</button>
        </>}
      </div>
      {error && <div className="flex items-start gap-2 text-xs text-rose-300" role="alert"><AlertCircle className="h-4 w-4 shrink-0" />{error}<button className="underline" disabled={busy} onClick={() => setReload(n => n + 1)}>Reload</button></div>}
      {preview && <p className="rounded-md border border-sky-500/30 bg-sky-500/10 p-3 text-xs text-sky-200">{format(preview.result.change.affected_rows)} affected rows · {format(preview.result.change.rows_removed)} removed. {preview.result.change.details}</p>}
    </section>
    {preview && <Comparison before={preview.result.before} after={preview.result.after} proposed />}
    {!preview && (config.mode !== "ml" || locked) && <Comparison before={state.original} after={state.current} proposed={false} />}
    <section className={panel + " space-y-3"}>
      <h3 className="text-sm font-semibold">Transformation history <span className="text-[#8B949E]">({state.recipe.history.length})</span></h3>
      {!state.recipe.history.length ? <p className="text-xs text-[#8B949E]">No transformations applied yet.</p> :
        <ol className="divide-y divide-[#26303C]">{state.recipe.history.map((step, i) => <li key={i} className="flex flex-wrap justify-between gap-2 py-3 text-xs">
          <div className="min-w-0"><p className="font-medium"><span className="mr-2 text-[#8B949E]">{i + 1}.</span>{methodLabel(step.operation.method)}{step.operation.column !== null ? ` · ${step.operation.column}` : ""}</p><p className="mt-1 break-words text-[#8B949E]">{step.details}</p></div>
          <span className="text-[#8B949E]">{format(step.affected_rows)} affected · {format(step.rows_removed)} removed</span>
        </li>)}</ol>}
    </section>
  </div>;
}
