import { useEffect, useState } from "react";
import { AlertCircle, Loader2 } from "lucide-react";
import {
  getOverview, getDistribution, getCorrelations, getVif, getRelationship,
  type Source, type Method, type Overview, type BoxSummary, type Distribution,
  type Correlations, type Vif, type Relationship,
} from "../../api/eda";
import type { DatasetMetadata } from "../../types/dataset";

const panel = "rounded-lg border border-[#26303C] bg-[#0E141C] p-4";
const field = "w-full rounded-md border border-[#303C4A] bg-[#101720] px-3 py-2 text-xs text-[#E6EDF3]";
const primary = "inline-flex items-center gap-2 rounded-md border border-sky-500/40 bg-sky-500/15 px-3 py-2 text-xs font-medium text-sky-200 hover:bg-sky-500/25 disabled:opacity-40";
const small = "text-xs text-[#8B949E]";
const fmt = (n: number | null) => n === null ? "Not assessed" : n === 0 ? "0" :
  (Math.abs(n) < 0.001 || Math.abs(n) >= 1e9) ? n.toExponential(3) :
  n.toLocaleString(undefined, { maximumFractionDigits: 4 });

function mapRange(value: number, min: number, max: number, start: number, end: number): number {
  const scale = Math.max(Math.abs(min), Math.abs(max)) || 1;
  const a = min / scale, b = max / scale;
  return a === b ? (start + end) / 2 : start + (value / scale - a) / (b - a) * (end - start);
}

function BoxPlot({ box, min = box.minimum, max = box.maximum }: { box: BoxSummary; min?: number; max?: number }) {
  const x = (v: number) => mapRange(v, min, max, 12, 308);
  return <div className="min-w-0">
    <svg role="img" aria-label={`Box plot: Q1 ${fmt(box.q1)}, median ${fmt(box.median)}, Q3 ${fmt(box.q3)}, ${box.outlier_count} IQR outliers`} viewBox="0 0 320 38" className="w-full max-w-xl">
      <line x1={x(box.lower_whisker)} x2={x(box.upper_whisker)} y1="19" y2="19" stroke="#8295A8" />
      {[box.lower_whisker, box.upper_whisker].map((v, i) => <line key={i} x1={x(v)} x2={x(v)} y1="12" y2="26" stroke="#8295A8" />)}
      <rect x={x(box.q1)} y="7" width={Math.max(1, x(box.q3) - x(box.q1))} height="24" fill="#0E7490" stroke="#67E8F9"><title>Q1 {fmt(box.q1)} · Q3 {fmt(box.q3)}</title></rect>
      <line x1={x(box.median)} x2={x(box.median)} y1="7" y2="31" stroke="#E6EDF3" strokeWidth="2"><title>Median {fmt(box.median)}</title></line>
    </svg>
    <div className="flex justify-between text-[10px] text-[#8B949E]"><span>{fmt(min)}</span><span>{fmt(max)}</span></div>
  </div>;
}

function DistributionView({ data }: { data: Distribution }) {
  const biggest = Math.max(1, ...data.histogram.map(b => b.count), ...data.categories.map(c => c.count), data.other_count);
  return <section className={panel + " space-y-4"}>
    <div><h3 className="text-sm font-semibold">{data.column}</h3><p className={small}>{fmt(data.valid_count)} valid · {fmt(data.excluded_count)} excluded</p></div>
    {!data.valid_count && <p className={small}>No valid observations to display.</p>}
    {data.histogram.length > 0 && <div className="space-y-2">
      <h4 className="text-xs font-medium">Frequency distribution</h4>
      <div className="flex h-48 items-end gap-px border-b border-l border-[#344253] px-1" role="img" aria-label="Histogram of valid numeric values">
        {data.histogram.map((bin, i) => <div key={i} className="flex-1 rounded-t-sm bg-sky-500/70 hover:bg-sky-300" style={{ height: `${100 * bin.count / biggest}%`, minHeight: bin.count ? 2 : 0 }} title={`${fmt(bin.lower)} to ${fmt(bin.upper)}: ${fmt(bin.count)} observations`} />)}
      </div>
      <div className="flex justify-between text-[10px] text-[#8B949E]"><span>{fmt(data.histogram[0].lower)}</span><span>{fmt(data.histogram[data.histogram.length - 1].upper)}</span></div>
      <details className={small}><summary className="cursor-pointer">Bin counts</summary><div className="mt-2 space-y-1">{data.histogram.map((b, i) => <div key={i}>{fmt(b.lower)} – {fmt(b.upper)}: {fmt(b.count)}</div>)}</div></details>
    </div>}
    {data.box && <div className="space-y-2 border-t border-[#26303C] pt-3">
      <h4 className="text-xs font-medium">Box plot · Tukey whiskers</h4><BoxPlot box={data.box} />
      <div className="flex flex-wrap gap-4 text-xs text-[#AAB7C4]"><span>Q1 {fmt(data.box.q1)}</span><span>Median {fmt(data.box.median)}</span><span>Q3 {fmt(data.box.q3)}</span><span>{fmt(data.box.outlier_count)} IQR outliers</span></div>
    </div>}
    {data.categories.length > 0 && <div className="space-y-2">
      <h4 className="text-xs font-medium">Most frequent values</h4>
      {[...data.categories.map(c => ({ ...c, other: false })), ...(data.other_count ? [{ label: "All other values (combined)", count: data.other_count, other: true }] : [])].map((c, i) => <div key={i} className="grid grid-cols-[minmax(0,1fr)_2fr_auto] items-center gap-3 text-xs">
        <span className="truncate text-[#B9C5D2]" title={c.label}>{c.label}</span>
        <div className="h-3 rounded-sm bg-[#202B38]"><div className={`h-full rounded-sm ${c.other ? "bg-slate-500" : "bg-sky-500/70"}`} style={{ width: `${100 * c.count / biggest}%` }} /></div>
        <span className="tabular-nums">{fmt(c.count)} ({fmt(c.count / data.valid_count * 100)}%)</span>
      </div>)}
    </div>}
  </section>;
}

function MatrixView({ matrix, vif }: { matrix: Correlations; vif: Vif }) {
  const status = { ok: "Finite", constant: "Constant column", collinear: "Perfect / near-perfect collinearity", insufficient_rows: "Insufficient complete rows" };
  return <div className="space-y-4">
    <section className={panel + " space-y-3"}>
      <div><h3 className="text-sm font-semibold">{matrix.method === "pearson" ? "Pearson" : "Spearman"} correlation heatmap</h3>
        <p className={small}>Pairwise complete finite rows. Hover over each cell for its observation count.</p></div>
      <div className="flex gap-3 text-xs text-[#AAB7C4]"><span className="text-rose-300">−1 negative</span><span>0 neutral</span><span className="text-sky-300">+1 positive</span><span>— undefined</span></div>
      <div className="overflow-x-auto"><table className="text-left text-xs border-separate border-spacing-1">
        <thead><tr><th /><>{matrix.columns.map(c => <th key={c} className="max-w-32 truncate px-1 py-2 font-medium" title={c}>{c}</th>)}</></tr></thead>
        <tbody>{matrix.columns.map((c, i) => <tr key={c}><th className="max-w-32 truncate pr-2 font-medium" title={c}>{c}</th>
          {matrix.values[i].map((value, j) => <td key={j} className="min-w-14 rounded-sm p-2 text-center tabular-nums" title={`${c} / ${matrix.columns[j]} · n=${matrix.counts[i][j]}`} style={{ background: value === null ? "#202833" : value >= 0 ? `rgba(14,165,233,${0.12 + Math.abs(value) * 0.62})` : `rgba(244,63,94,${0.12 + Math.abs(value) * 0.62})` }}>{value === null ? "—" : value.toFixed(2)}</td>)}
        </tr>)}</tbody>
      </table></div>
    </section>
    <section className={panel + " space-y-3"}>
      <div><h3 className="text-sm font-semibold">Variance inflation factor (VIF)</h3><p className={small}>Complete-case analysis · {fmt(vif.complete_rows)} rows. Values above 5 warrant investigation; they do not automatically justify dropping a variable.</p></div>
      <div className="overflow-x-auto"><table className="w-full text-left text-xs">
        <thead className="text-[#8B949E]"><tr><th className="py-2">Column</th><th>VIF</th><th>Status</th></tr></thead>
        <tbody>{vif.values.map(v => <tr key={v.column} className="border-t border-[#26303C]"><td className="py-2 break-all">{v.column}</td><td className={v.value !== null && v.value > 5 ? "text-amber-300" : ""}>{v.value === null ? "—" : fmt(v.value)}</td><td className="text-[#AAB7C4]">{status[v.status]}</td></tr>)}</tbody>
      </table></div>
    </section>
  </div>;
}

function Scatter({ result }: { result: Relationship }) {
  const xs = result.points.map(p => p[0]), ys = result.points.map(p => p[1]);
  if (!xs.length) return <p className={small}>No complete numeric pairs.</p>;
  const xmin = Math.min(...xs), xmax = Math.max(...xs), ymin = Math.min(...ys), ymax = Math.max(...ys);
  return <div><div className="flex justify-between text-xs text-[#8B949E]"><span>{result.y} · {fmt(ymin)} to {fmt(ymax)}</span><span>{fmt(xs.length)} of {fmt(result.valid_count)} pairs shown</span></div>
    <svg role="img" aria-label={`Scatter plot of ${result.x} and ${result.y}, ${xs.length} displayed points`} viewBox="0 0 600 260" className="mt-2 w-full max-w-3xl">
      <path d="M28 8V236H588" stroke="#526174" fill="none" />
      {result.points.map(([x, y], i) => <circle key={i} cx={mapRange(x, xmin, xmax, 35, 581)} cy={mapRange(y, ymin, ymax, 229, 15)} r="3" fill="#38BDF8" fillOpacity=".65"><title>{result.x}: {fmt(x)} · {result.y}: {fmt(y)}</title></circle>)}
      <text x="28" y="253" fontSize="11" fill="#8B949E">{fmt(xmin)}</text><text x="588" y="253" fontSize="11" fill="#8B949E" textAnchor="end">{fmt(xmax)}</text>
    </svg><p className="text-center text-xs text-[#8B949E]">{result.x}</p>
  </div>;
}

function RelationshipView({ result }: { result: Relationship }) {
  const magnitude = Math.abs(result.effect ?? 0);
  const strength = result.effect === null ? "Not assessed" : magnitude >= 0.7 ? "Strong" : magnitude >= 0.3 ? "Moderate" : "Weak";
  const min = Math.min(...result.groups.map(g => g.box.minimum)), max = Math.max(...result.groups.map(g => g.box.maximum));
  return <section className={panel + " space-y-4"}>
    <div><h3 className="text-sm font-semibold">{result.x} × {result.y}</h3><p className={small}>{fmt(result.valid_count)} complete pairs · {fmt(result.excluded_count)} excluded</p></div>
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {[[result.effect_name, fmt(result.effect)], ["Effect (heuristic)", strength], [result.test.name, fmt(result.test.statistic)], ["Permutation p-value", fmt(result.test.p_value)]].map(([label, value]) => <div key={label} className="rounded-md border border-[#26303C] bg-[#111923] p-3"><p className={small}>{label}</p><p className="mt-1 text-base font-semibold tabular-nums">{value}</p></div>)}
    </div>
    <p className={small}>{result.test.note} {result.test.p_value !== null && (result.test.p_value < 0.05 ? "Evidence against the null at an unadjusted 5% level." : "Insufficient evidence against the null at a 5% level.")} Association does not establish causation.</p>
    {result.kind === "numeric_numeric" && <Scatter result={result}/>}
    {result.kind === "numeric_category" && <div className="space-y-3">
      <h4 className="text-xs font-medium">Grouped distribution of {result.numeric_column} (common axis)</h4>
      {result.groups.map((group, i) => <div key={i} className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_2fr]"><div className="min-w-0 text-xs"><p className="break-words font-medium">{group.label}</p><p className={small}>n={fmt(group.count)} · mean {fmt(group.mean)} · median {fmt(group.box.median)}</p></div><BoxPlot box={group.box} min={min} max={max}/></div>)}
    </div>}
    {result.kind === "category_category" && <div className="overflow-x-auto">
      <h4 className="mb-2 text-xs font-medium">Contingency table · counts</h4>
      <table className="text-xs border-separate border-spacing-1 text-left"><thead><tr><th>{result.x} / {result.y}</th>{result.column_labels.map((label, i) => <th className="p-2" key={i}>{label}</th>)}</tr></thead>
        <tbody>{result.row_labels.map((label, i) => <tr key={i}><th className="p-2 font-medium">{label}</th>{result.contingency[i].map((count, j) => <td className="rounded-sm bg-[#182635] p-2 text-center tabular-nums" key={j}>{fmt(count)}</td>)}</tr>)}</tbody></table>
    </div>}
  </section>;
}

export function DatasetEdaPanel({ dataset, stage }: { dataset: DatasetMetadata; stage: "eda" | "relationships" }) {
  const [source, setSource] = useState<Source>("original");
  const [overview, setOverview] = useState<Overview | null>(null);
  const [column, setColumn] = useState("");
  const [bins, setBins] = useState(15);
  const [method, setMethod] = useState<Method>("pearson");
  const [selected, setSelected] = useState<string[]>([]);
  const [x, setX] = useState("");
  const [y, setY] = useState("");
  const [distribution, setDistribution] = useState<Distribution | null>(null);
  const [matrix, setMatrix] = useState<{ correlations: Correlations; vif: Vif } | null>(null);
  const [relationship, setRelationship] = useState<Relationship | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    setLoading(true); setError(""); setOverview(null); setDistribution(null); setMatrix(null); setRelationship(null);
    getOverview(dataset, source).then(data => {
      if (!active) return;
      setOverview(data); setColumn(data.columns[0]?.name ?? "");
      const numeric = data.columns.filter(c => c.kind === "numerical").map(c => c.name);
      const eligible = data.columns.filter(c => c.kind !== "datetime" && (c.kind === "numerical" || c.distinct_count <= 20)).map(c => c.name);
      setSelected(numeric.slice(0, 8)); setX(eligible[0] ?? ""); setY(eligible[1] ?? "");
    }).catch(error => { if (active) setError(String(error.message ?? error)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [dataset, source, reload]);

  async function run(work: () => Promise<void>) {
    setBusy(true); setError("");
    try { await work(); } catch (error) { setError(error instanceof Error ? error.message : "Analysis failed."); }
    finally { setBusy(false); }
  }
  const disabled = busy || loading;
  const numeric = overview?.columns.filter(c => c.kind === "numerical") ?? [];
  const eligible = overview?.columns.filter(c => c.kind !== "datetime" && (c.kind === "numerical" || c.distinct_count <= 20)) ?? [];
  return <div className="space-y-4">
    <section className={panel + " space-y-3"}>
      <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="text-base font-semibold">{stage === "eda" ? "Exploratory data analysis" : "Statistical relationships"}</h2><p className={small}>{overview ? `${fmt(overview.row_count)} rows · ${overview.columns.length} columns` : "Select a dataset source."}</p></div>
        <label className="space-y-1 text-xs text-[#AAB7C4]">Data source<select className={field} disabled={disabled} value={source} onChange={e => setSource(e.target.value as Source)}><option value="original">Original dataset</option><option value="cleaned">Current cleaned dataset</option></select></label>
      </div>
      {overview?.training_only && <p className="rounded-md border border-sky-500/30 bg-sky-500/10 p-2 text-xs text-sky-200">ML mode: analysis is restricted to training rows for both sources. Holdout data is excluded.</p>}
      {loading && <p className="flex items-center gap-2 text-xs"><Loader2 className="h-4 w-4 animate-spin"/> Loading analysis workspace…</p>}
      {error && <p role="alert" className="flex items-center gap-2 text-xs text-rose-300"><AlertCircle className="h-4 w-4 shrink-0"/>{error} <button disabled={disabled} className="underline" onClick={() => setReload(n => n + 1)}>Reload</button></p>}
    </section>
    {overview && (stage === "eda" ? <>
      <section className={panel + " space-y-3"}>
        <h3 className="text-sm font-semibold">Column distribution</h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="space-y-1 text-xs text-[#AAB7C4]">Column<select className={field} value={column} disabled={busy} onChange={e => { setColumn(e.target.value); setDistribution(null); }}>{overview.columns.map(c => <option key={c.name} value={c.name}>{c.name} ({c.kind})</option>)}</select></label>
          {overview.columns.find(c => c.name === column)?.kind === "numerical" && <label className="space-y-1 text-xs text-[#AAB7C4]">Histogram bins<select className={field} value={bins} disabled={busy} onChange={e => { setBins(Number(e.target.value)); setDistribution(null); }}>{[5, 10, 15, 20, 30, 50].map(n => <option key={n}>{n}</option>)}</select></label>}
        </div>
        <button className={primary} disabled={busy || !column} onClick={() => void run(async () => { setDistribution(null); setDistribution(await getDistribution(dataset, source, overview.revision, column, bins)); })}>{busy && <Loader2 className="h-3.5 w-3.5 animate-spin"/>} Analyze column</button>
      </section>
      {distribution && <DistributionView data={distribution}/>}
    </> : <>
      <section className={panel + " space-y-3"}>
        <h3 className="text-sm font-semibold">Correlation and multicollinearity</h3>
        {numeric.length ? <>
          <label className="space-y-1 text-xs text-[#AAB7C4]">Correlation method<select className={field} disabled={busy} value={method} onChange={e => { setMethod(e.target.value as Method); setMatrix(null); setRelationship(null); }}><option value="pearson">Pearson (linear)</option><option value="spearman">Spearman (rank)</option></select></label>
          <p className={small}>Select numerical columns (up to 20). {selected.length} selected.</p>
          <div className="grid max-h-44 gap-2 overflow-y-auto sm:grid-cols-2 lg:grid-cols-3">{numeric.map(c => <label key={c.name} className="flex min-w-0 items-center gap-2 text-xs text-[#B9C5D2]"><input type="checkbox" checked={selected.includes(c.name)} disabled={busy || (!selected.includes(c.name) && selected.length >= 20)} onChange={e => { setSelected(s => e.target.checked ? [...s,c.name] : s.filter(n => n !== c.name)); setMatrix(null); }}/><span className="truncate" title={c.name}>{c.name}</span></label>)}</div>
          <button className={primary} disabled={busy || selected.length < 2} onClick={() => void run(async () => {
            setMatrix(null);
            const [correlations, vif] = await Promise.all([getCorrelations(dataset, source, overview.revision, selected, method), getVif(dataset, source, overview.revision, selected)]);
            setMatrix({ correlations, vif });
          })}>Compute matrix & VIF</button>
        </> : <p className={small}>No numerical columns are available.</p>}
      </section>
      {matrix && <MatrixView matrix={matrix.correlations} vif={matrix.vif}/>}
      <section className={panel + " space-y-3"}>
        <h3 className="text-sm font-semibold">Inspect a relationship</h3>
        <p className={small}>Numeric pairs use correlation; numeric-category pairs use Welch t or ANOVA F; discrete pairs use chi-square. Category columns must have at most 20 values. Inference uses permutation p-values.</p>
        <div className="grid gap-3 sm:grid-cols-2">
          {([["First column", x, setX], ["Second column", y, setY]] as const).map(([label, val, setter]) =>
            <label key={String(label)} className="space-y-1 text-xs text-[#AAB7C4]">{String(label)}<select className={field} disabled={busy} value={String(val)} onChange={e => { setter(e.target.value); setRelationship(null); }}>{eligible.map(c => <option key={c.name} value={c.name}>{c.name} ({c.kind})</option>)}</select></label>)}
        </div>
        <button className={primary} disabled={busy || !x || !y || x === y} onClick={() => void run(async () => { setRelationship(null); setRelationship(await getRelationship(dataset, source, overview.revision, x, y, method)); })}>{busy && <Loader2 className="h-3.5 w-3.5 animate-spin"/>} Analyze relationship</button>
      </section>
      {relationship && <RelationshipView result={relationship}/>}
    </>)}
  </div>;
}
