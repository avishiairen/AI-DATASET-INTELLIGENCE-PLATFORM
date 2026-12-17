import { useEffect, useState } from "react";
import { AlertCircle, ChevronDown, ChevronLeft, ChevronRight, Loader2, Search } from "lucide-react";
import { getDatasetIssues, getDatasetProfile, getDatasetQuality } from "../../api/datasets";
import type { DatasetMetadata, DatasetProfile, IssuePage, QualityAssessment, SemanticType, Severity } from "../../types/dataset";
import { formatBytes } from "../layout/SemanticTypeBadge";
import { formatNumber, ProfileColumnDetail } from "./ProfileColumnDetail";

const panel = "rounded-lg border border-[#263242] bg-[#101720]";
const control = "rounded-md border border-[#2A3441] bg-[#0D1218] px-3 py-2 text-xs text-[#E6EDF3] focus:outline-none focus:ring-1 focus:ring-sky-400";
const severityStyle: Record<Severity, string> = { High: "text-rose-300 bg-rose-500/10", Medium: "text-amber-300 bg-amber-500/10", Low: "text-sky-300 bg-sky-500/10" };
const types: SemanticType[] = ["numerical", "categorical", "datetime", "text", "boolean"];
const typeColor: Record<SemanticType, string> = { numerical: "bg-sky-400", categorical: "bg-violet-400", datetime: "bg-teal-400", text: "bg-slate-400", boolean: "bg-amber-400" };

function PageControls({ offset, limit, total, disabled, onChange }: {offset: number; limit: number; total: number; disabled: boolean; onChange: (offset: number) => void}) {
  return <div className="flex items-center justify-between gap-3 border-t border-[#263242] px-4 py-3 text-xs text-[#9BA5B1]">
    <span>{total ? `${offset+1}–${Math.min(offset+limit,total)} of ${formatNumber(total)}` : "0 results"}</span>
    <div className="flex gap-2">
      <button aria-label="Previous page" disabled={disabled || offset === 0} onClick={() => onChange(Math.max(0,offset-limit))} className="rounded-md border border-[#263242] p-1.5 hover:bg-[#1F2937] disabled:opacity-30"><ChevronLeft size={15}/></button>
      <button aria-label="Next page" disabled={disabled || offset+limit>=total} onClick={() => onChange(offset+limit)} className="rounded-md border border-[#263242] p-1.5 hover:bg-[#1F2937] disabled:opacity-30"><ChevronRight size={15}/></button>
    </div>
  </div>;
}

function Overview({ profile, quality }: {profile: DatasetProfile; quality: QualityAssessment}) {
  const metrics = [
    ["Rows", formatNumber(profile.row_count)], ["Columns", formatNumber(profile.column_count)],
    ["Total cells", formatNumber(profile.total_cells)], ["Memory (DataFrame)", formatBytes(profile.memory_bytes)],
    ["Missing cells", formatNumber(profile.missing_cells)], ["Rows with missing", formatNumber(profile.rows_with_missing)],
    ["Excess duplicate rows", formatNumber(profile.duplicate_rows)], ["Rows in duplicate groups", formatNumber(profile.rows_in_duplicate_groups)],
  ];
  return <div className="space-y-4">
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">{metrics.map(([label,value]) => <div key={label} className={`${panel} p-4`}>
      <p className="text-xs text-[#8B949E]">{label}</p><p className="mt-2 font-mono text-xl font-semibold text-[#E6EDF3]">{value}</p>
    </div>)}</div>
    <div className={`${panel} p-5`}>
      <h3 className="text-sm font-semibold">Duplicate record analysis</h3>
      <div className="mt-3 flex h-3 overflow-hidden rounded bg-[#263242]" role="img" aria-label={`${profile.duplicate_rows} excess copies, ${profile.rows_in_duplicate_groups-profile.duplicate_rows} first rows in repeated groups, ${profile.row_count-profile.rows_in_duplicate_groups} unique rows`}>
        {([
          ["Rows occurring once", profile.row_count-profile.rows_in_duplicate_groups, "bg-sky-400"],
          ["First rows in repeated groups", profile.rows_in_duplicate_groups-profile.duplicate_rows, "bg-slate-400"],
          ["Excess copies", profile.duplicate_rows, "bg-amber-400"],
        ] as const).map(([label,count,color])=><div key={label} title={`${label}: ${count}`} className={color} style={{width:`${profile.row_count ? 100*count/profile.row_count : 0}%`}}/>)}
      </div>
      <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-xs text-[#9BA5B1]">
        <span>Once: {formatNumber(profile.row_count-profile.rows_in_duplicate_groups)}</span><span>First in group: {formatNumber(profile.rows_in_duplicate_groups-profile.duplicate_rows)}</span><span>Excess: {formatNumber(profile.duplicate_rows)}</span>
      </div>
      <p className="mt-2 text-xs text-[#8B949E]">Exact repeated rows are review candidates; legitimate repeated business events are not automatically errors.</p>
    </div>
    <div className={`${panel} p-5`}>
      <h3 className="text-sm font-semibold">Column type distribution</h3>
      <div className="mt-4 flex h-3 overflow-hidden rounded bg-[#263242]" role="img" aria-label={types.map(t => `${t}: ${profile.semantic_type_counts[t]} columns`).join(", ")}>
        {types.map(t => <div key={t} title={`${t}: ${profile.semantic_type_counts[t]}`} className={typeColor[t]} style={{width:`${profile.column_count ? 100*profile.semantic_type_counts[t]/profile.column_count : 0}%`}}/>)}
      </div>
      <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-xs text-[#9BA5B1]">{types.map(t => <span key={t} className="flex items-center gap-2 capitalize"><span className={`h-2 w-2 rounded-full ${typeColor[t]}`}/>{t} <span className="font-mono text-[#E6EDF3]">{profile.semantic_type_counts[t]}</span></span>)}</div>
    </div>
    <div className={`${panel} p-5`}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div><h3 className="text-sm font-semibold">Observed data quality</h3><p className="mt-1 text-xs text-[#9BA5B1]">Assessed weight coverage: {formatNumber(quality.assessed_weight_percent)}%</p></div>
        <div className="text-right"><span className="font-mono text-3xl font-semibold text-sky-300">{formatNumber(quality.quality_score)}</span><span className="ml-1 text-xs text-[#8B949E]">/ 100</span></div>
      </div>
      <div className="mt-5 space-y-3">{quality.dimensions.map(d => <div key={d.name} className="grid grid-cols-[1fr_74px] items-start gap-3 rounded-md border border-[#263242] p-3">
        <div><div className="flex flex-wrap items-center gap-2"><span className="text-xs font-medium">{d.name}</span><span className={`rounded px-1.5 py-0.5 text-[10px] ${d.status==="assessed"?"bg-emerald-500/10 text-emerald-300":"bg-[#212832] text-[#9BA5B1]"}`}>{d.status.replace("_", " ")}</span></div>
          <p className="mt-1 text-xs leading-relaxed text-[#9BA5B1]">{d.explanation}</p>
          <p className="mt-1 text-[11px] text-[#8B949E]">Nominal {d.nominal_weight}% · effective {formatNumber(d.effective_weight)}%</p>
          {d.score !== null && <div className="mt-2 h-1.5 rounded bg-[#263242]"><div className={`h-full rounded ${d.status==="assessed"?"bg-sky-400":"bg-slate-500"}`} style={{width:`${d.score}%`}}/></div>}
        </div><div className="text-right font-mono text-sm">{d.score === null ? "—" : `${formatNumber(d.score)}%`}</div>
      </div>)}</div>
      <details className="mt-4 text-xs leading-relaxed text-[#9BA5B1]"><summary className="cursor-pointer text-sky-300">Scoring methodology</summary><p className="mt-2">{quality.methodology}</p></details>
    </div>
  </div>;
}

export function DatasetProfilePanel({ dataset }: { dataset: DatasetMetadata }) {
  const [profile, setProfile] = useState<DatasetProfile | null>(null);
  const [quality, setQuality] = useState<QualityAssessment | null>(null);
  const [issues, setIssues] = useState<IssuePage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [kind, setKind] = useState<SemanticType | "">("");
  const [missing, setMissing] = useState(false);
  const [offset, setOffset] = useState(0);
  const [issueOffset, setIssueOffset] = useState(0);
  const [severity, setSeverity] = useState<Severity | "">("");
  useEffect(() => {
    const controller = new AbortController();
    setBusy(true); setError(null);
    Promise.all([
      getDatasetProfile(dataset.dataset_id, dataset.active_sheet, {offset, limit: 20, search, type: kind, missing}, controller.signal),
      getDatasetQuality(dataset.dataset_id, dataset.active_sheet, controller.signal),
      getDatasetIssues(dataset.dataset_id, dataset.active_sheet, issueOffset, severity, controller.signal),
    ]).then(([p,q,i]) => {
      if (!controller.signal.aborted) {setProfile(p); setQuality(q); setIssues(i); setBusy(false);}
    }, (err: unknown) => {
      if (!controller.signal.aborted) {setError(err instanceof Error ? err.message : "Unable to load profile"); setBusy(false);}
    });
    return () => controller.abort();
  }, [dataset.dataset_id, dataset.active_sheet, offset, search, kind, missing, issueOffset, severity, attempt]);

  const errorView = error && <div role="alert" className="flex items-center gap-3 rounded-md border border-rose-500/35 p-4 text-sm text-rose-200"><AlertCircle size={16}/><span>{error}</span><button className="ml-auto rounded border border-rose-500/40 px-3 py-1" onClick={()=>setAttempt(n=>n+1)}>Retry</button></div>;
  if (!profile || !quality || !issues) return errorView || <div role="status" className="flex items-center justify-center gap-2 py-16 text-sm text-[#8B949E]"><Loader2 className="h-4 w-4 animate-spin text-sky-400"/> Profiling full dataset…</div>;
  return <section className="space-y-5" aria-label="Data profiling" aria-busy={busy}>
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h2 className="text-lg font-semibold">Data quality & profiling</h2><p className="mt-1 text-xs text-[#8B949E]">Full active sheet · original data preserved</p></div>
      {busy && <span role="status" className="flex gap-2 text-xs text-[#9BA5B1]"><Loader2 size={14} className="animate-spin"/>Updating…</span>}
    </div>
    {errorView}
    <Overview profile={profile} quality={quality}/>
    <div className={panel}>
      <div className="border-b border-[#263242] p-4">
        <h3 className="text-sm font-semibold">Column diagnostics</h3><p className="mt-1 text-xs text-[#9BA5B1]">Expand a column to see statistics, distributions and potential issues. Missingness bars use the full row count.</p>
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <form className="flex min-w-[180px] flex-1 items-center gap-1" onSubmit={e=>{e.preventDefault(); setOffset(0); setSearch(searchInput);}}>
            <input aria-label="Search columns" placeholder="Search columns…" maxLength={200} value={searchInput} onChange={e=>setSearchInput(e.target.value)} className={`${control} min-w-0 flex-1`}/>
            <button aria-label="Apply search" className={control}><Search size={15}/></button>
          </form>
          <select aria-label="Column type" className={control} value={kind} onChange={e=>{setOffset(0);setKind(e.target.value as SemanticType | "");}}><option value="">All types</option>{types.map(t=><option key={t} value={t}>{t}</option>)}</select>
          <label className="flex items-center gap-2 px-2 text-xs text-[#9BA5B1]"><input type="checkbox" checked={missing} onChange={e=>{setOffset(0);setMissing(e.target.checked);}}/>Missing only</label>
        </div>
      </div>
      <div className="divide-y divide-[#263242]">
        {profile.columns.length === 0 && <p className="p-5 text-sm text-[#9BA5B1]">No columns match these filters.</p>}
        {profile.columns.map(c => <details key={c.position} className="group">
          <summary className="grid cursor-pointer list-none grid-cols-[minmax(100px,1.2fr)_minmax(90px,1fr)_64px_20px] items-center gap-3 px-4 py-3 hover:bg-[#151D27] sm:grid-cols-[minmax(150px,1.2fr)_minmax(120px,1fr)_90px_20px]">
            <div className="min-w-0"><p title={c.name} className="truncate text-sm font-medium">{c.name}</p><p className="mt-1 text-xs capitalize text-[#8B949E]">{c.semantic_type}{c.identifier_candidate ? " · possible ID" : c.constant ? " · constant" : c.near_constant ? " · near constant" : ""}</p></div>
            <div title={`${c.missing_count} missing observations`}><div className="flex justify-between gap-1 text-[11px] text-[#9BA5B1]"><span>Missing</span><span className="font-mono">{formatNumber(c.missing_percent)}%</span></div><div className="mt-1 h-1.5 rounded bg-[#263242]"><div className="h-full rounded bg-amber-400" style={{width:`${c.missing_percent}%`}}/></div></div>
            <div className="text-right text-xs"><span className="font-mono">{formatNumber(c.distinct_count)}</span><p className="text-[11px] text-[#8B949E]">Distinct</p></div>
            <ChevronDown size={16} className="text-[#8B949E] transition group-open:rotate-180"/>
          </summary><ProfileColumnDetail column={c}/>
        </details>)}
      </div>
      <PageControls offset={profile.column_offset} limit={profile.column_limit} total={profile.column_matches} disabled={busy} onChange={setOffset}/>
    </div>
    <div className={panel}>
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#263242] p-4">
        <div><h3 className="text-sm font-semibold">Review issues & recommendations</h3><p className="mt-1 text-xs text-[#9BA5B1]">{formatNumber(profile.issue_count)} findings · no automatic cleaning</p></div>
        <select aria-label="Filter severity" className={control} value={severity} onChange={e=>{setIssueOffset(0);setSeverity(e.target.value as Severity | "");}}><option value="">All severities</option>{(["High","Medium","Low"] as const).map(s=><option key={s} value={s}>{s} ({issues.severity_counts[s]})</option>)}</select>
      </div>
      {issues.issues.length === 0 ? <p className="p-5 text-sm text-[#9BA5B1]">No findings for the selected severity. This does not guarantee factual accuracy.</p> : <div className="space-y-4 p-4">
        {(["High","Medium","Low"] as const).map(level => {
          const group = issues.issues.filter(i=>i.severity===level);
          return group.length > 0 && <div key={level} className="space-y-2">
            <h4 className={`text-xs font-semibold uppercase tracking-wide ${severityStyle[level].split(" ")[0]}`}>{level} severity</h4>
            {group.map((i,index)=><details key={index} className="rounded-md border border-[#263242]">
              <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-3 px-3 py-3 hover:bg-[#151D27]">
                <div><p className="text-sm font-medium">{i.title}</p><p className="mt-1 text-xs text-[#9BA5B1]">{i.affected_columns.join(", ") || "Dataset"} · {i.category}</p></div>
                <span className={`rounded px-2 py-1 font-mono text-xs ${severityStyle[level]}`}>{formatNumber(i.affected_records)} records · {formatNumber(i.affected_percent)}%</span>
              </summary>
              <div className="space-y-2 border-t border-[#263242] px-3 py-3 text-xs leading-relaxed text-[#9BA5B1]"><p>{i.explanation}</p><p><strong className="text-[#E6EDF3]">Recommended action:</strong> {i.recommended_action}</p><p><strong className="text-[#E6EDF3]">Why:</strong> {i.recommendation_reason}</p></div>
            </details>)}
          </div>;
        })}
      </div>}
      <PageControls offset={issues.offset} limit={issues.limit} total={issues.total} disabled={busy} onChange={setIssueOffset}/>
    </div>
  </section>;
}
