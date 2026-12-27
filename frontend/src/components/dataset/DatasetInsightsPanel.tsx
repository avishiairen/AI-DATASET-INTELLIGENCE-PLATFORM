import { useEffect, useState } from "react";
import { AlertCircle, Download, FileArchive, FileSpreadsheet, FileText, Loader2, Sparkles } from "lucide-react";
import { downloadReport, getInsights, prioritizeInsights, type InsightReport, type ReportFormat } from "../../api/insights";
import type { Source } from "../../api/eda";
import type { DatasetMetadata } from "../../types/dataset";

const panel = "rounded-lg border border-[#26303C] bg-[#0E141C] p-4";
const small = "text-xs text-[#8B949E]";
const field = "w-full rounded-md border border-[#303C4A] bg-[#101720] px-3 py-2 text-xs text-[#E6EDF3]";
const button = "inline-flex items-center justify-center gap-2 rounded-md border border-sky-500/40 bg-sky-500/15 px-3 py-2 text-xs font-medium text-sky-200 hover:bg-sky-500/25 disabled:opacity-40";
const fmt = (n: number | null) => n === null ? "Not assessed" : n.toLocaleString(undefined, { maximumFractionDigits: 2 });
const severity = { High: "text-rose-300 border-rose-500/30 bg-rose-500/10", Medium: "text-amber-300 border-amber-500/30 bg-amber-500/10", Low: "text-[#AAB7C4] border-[#344253] bg-[#18212C]" };
const downloads = [
  { format: "html", title: "Analytics report", icon: FileText, description: "Standalone, print-ready HTML with quality scores, findings, statistics and transformation history." },
  { format: "zip", title: "Complete export bundle", icon: FileArchive, description: "Report, selected data CSV, full profile, verified findings, recipe and manifest." },
  { format: "csv", title: "Dataset CSV", icon: FileSpreadsheet, description: "All rows and columns from the selected analysis scope, without an index." },
] as const;

export function DatasetInsightsPanel({ dataset, stage }: { dataset: DatasetMetadata; stage: "ai" | "export" }) {
  const [source, setSource] = useState<Source>("original");
  const [report, setReport] = useState<InsightReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [consent, setConsent] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    setLoading(true); setReport(null); setError(""); setSuccess(""); setConsent(false);
    getInsights(dataset, source).then(data => { if (active) setReport(data); })
      .catch(err => { if (active) setError(err instanceof Error ? err.message : "Could not load the analysis."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [dataset, source, reload]);

  async function run(action: () => Promise<void>) {
    setBusy(true); setError(""); setSuccess("");
    try { await action(); } catch (err) { setError(err instanceof Error ? err.message : "Request failed."); }
    finally { setBusy(false); }
  }
  async function exportFile(format: ReportFormat) {
    if (!report) return;
    await run(async () => { await downloadReport(dataset, report, format); setSuccess(`${format.toUpperCase()} download prepared.`); });
  }
  const disabled = loading || busy;
  return <div className="space-y-4">
    <section className={panel + " space-y-3"}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><h2 className="text-base font-semibold">{stage === "ai" ? "Evidence-backed insights" : "Export & reports"}</h2>
          <p className={small}>{stage === "ai" ? "Verified findings and recommended next steps from your dataset." : "Download a snapshot of the selected dataset and its analysis."}</p></div>
        <label className="space-y-1 text-xs text-[#AAB7C4]">Data source<select className={field} value={source} disabled={disabled} onChange={e => setSource(e.target.value as Source)}>
          <option value="original">Original dataset</option><option value="cleaned">Current cleaned dataset</option>
        </select></label>
      </div>
      {loading && <p className="flex items-center gap-2 text-xs"><Loader2 className="h-4 w-4 animate-spin" /> Computing verified findings…</p>}
      {report?.training_only && <p className="rounded-md border border-sky-500/30 bg-sky-500/10 p-2 text-xs text-sky-200">ML mode: training rows only. Holdout data is excluded. Export holdout separately in the Cleaning workspace.</p>}
      {error && <div role="alert" className="flex items-start gap-2 text-xs text-rose-300"><AlertCircle className="h-4 w-4 shrink-0"/><span>{error}</span><button className="underline" disabled={disabled} onClick={() => setReload(n => n+1)}>Reload</button></div>}
      {success && <p role="status" className="text-xs text-emerald-300">{success}</p>}
      {report && <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-5">
        {[
          ["Rows", fmt(report.row_count)], ["Columns", fmt(report.column_count)],
          ["Missing cells", fmt(report.missing_cells)], ["Exact duplicates", fmt(report.duplicate_rows)],
          ["Quality / 100", fmt(report.quality_score)],
        ].map(([label,value]) => <div key={label} className="rounded-md border border-[#26303C] bg-[#111923] p-3"><p className={small}>{label}</p><p className="mt-1 text-sm font-semibold tabular-nums">{value}</p></div>)}
      </div>}
      {report && <p className={small}>Quality assessment covers {fmt(report.assessed_weight_percent)}% of nominal scoring weight; it is not proof of factual accuracy.</p>}
    </section>
    {report && stage === "ai" && <>
      <section className={panel + " space-y-3"}>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div><h3 className="text-sm font-semibold">Finding prioritization</h3><p className={small}>Local explanations always use computed evidence. Optional Gemini ranking cannot add or rewrite findings.</p></div>
          <span className="rounded-md border border-[#303C4A] px-2 py-1 text-xs text-[#B9C5D2]">{report.ranking === "gemini" ? `Gemini · ${report.model}` : "Local ranking"}</span>
        </div>
        {report.ai_available && report.findings.length > 0 ? <>
          <label className="flex items-start gap-2 text-xs leading-5 text-[#B9C5D2]">
            <input className="mt-1" type="checkbox" checked={consent} disabled={busy} onChange={e => setConsent(e.target.checked)}/>
            I approve sending only aggregate finding types, counts, percentages and correlation statistics to Gemini for ordering. No raw rows, column names, filenames or category values are sent.
          </label>
          <button className={button} disabled={busy || !consent} onClick={() => void run(async () => {
            setReport(await prioritizeInsights(dataset, report)); setConsent(false);
          })}>{busy ? <Loader2 className="h-3.5 w-3.5 animate-spin"/> : <Sparkles className="h-3.5 w-3.5"/>} Prioritize with AI</button>
        </> : <p className={small}>{report.ai_available ? "No findings to prioritize." : "AI ranking is optional. Configure a backend Gemini API key to enable it; local findings need no key."}</p>}
        {report.warning && <p role="status" className="rounded-md border border-amber-500/30 bg-amber-500/10 p-2 text-xs text-amber-200">{report.warning}</p>}
      </section>
      <section className={panel + " space-y-3"}>
        <h3 className="text-sm font-semibold">{report.findings.length} evidence-backed findings</h3>
        <p className={small}>{report.total_quality_issues} total quality issues · {report.correlation_columns_analyzed} of {report.correlation_columns_eligible} eligible numeric columns examined for strong associations.</p>
        {!report.findings.length && <p className={small}>No findings met the current detection thresholds. This does not establish that the dataset is error-free.</p>}
        <div className="space-y-2">{report.findings.map(f => <article key={f.evidence_id} className="rounded-md border border-[#26303C] bg-[#111923] p-3 space-y-2">
          <div className="flex flex-wrap items-start justify-between gap-2"><div><h4 className="text-sm font-semibold break-words">{f.title}</h4><p className={small + " break-words"}>{f.evidence_id} · {f.category} · {f.columns.join(", ") || "Dataset-wide"}</p></div><span className={`rounded border px-2 py-1 text-xs ${severity[f.severity]}`}>{f.severity}</span></div>
          <p className="text-xs font-medium text-sky-200">{f.evidence}</p>
          <p className="text-xs leading-5 text-[#B9C5D2]">{f.explanation}</p>
          <p className="text-xs leading-5 text-[#D2DAE2]"><strong>Recommended action: </strong>{f.recommendation}</p>
        </article>)}</div>
        <details className={small}><summary className="cursor-pointer">Methodology and coverage</summary><p className="mt-2 leading-relaxed">{report.methodology}</p></details>
      </section>
    </>}
    {report && stage === "export" && <section className={panel + " space-y-4"}>
      <div><h3 className="text-sm font-semibold">Download options</h3><p className={small}>Reports use the same verified local statistics. Export never calls an external AI provider.</p></div>
      <div className="grid gap-3 md:grid-cols-3">{downloads.map(({ format, title, icon: Icon, description }) => <article key={format} className="flex flex-col gap-3 rounded-md border border-[#26303C] bg-[#111923] p-4">
        <Icon className="h-5 w-5 text-sky-300"/><div className="flex-1"><h4 className="text-sm font-medium">{title}</h4><p className={small + " mt-1 leading-relaxed"}>{description}</p></div>
        <button className={button} disabled={busy} onClick={() => void exportFile(format)}>{busy ? <Loader2 className="h-3.5 w-3.5 animate-spin"/> : <Download className="h-3.5 w-3.5"/>} Download {format.toUpperCase()}</button>
      </article>)}</div>
      <p className={small}>CSV preserves the data, including text that may resemble spreadsheet formulas. Import it as data, not executable formulas. CSV does not preserve pandas data types.</p>
    </section>}
  </div>;
}
