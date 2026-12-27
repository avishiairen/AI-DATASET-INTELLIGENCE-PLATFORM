import type { ColumnProfile, NumericProfile } from "../../types/dataset";

export const formatNumber = (value: number | null | undefined) => {
  if (value === null || value === undefined) return "—";
  if (value !== 0 && (Math.abs(value) < 0.001 || Math.abs(value) >= 1e9)) return value.toExponential(3);
  return value.toLocaleString(undefined, { maximumFractionDigits: 3 });
};

export function StatGrid({ entries }: { entries: ReadonlyArray<readonly [string, string | number | null]> }) {
  return <dl className="grid grid-cols-2 gap-x-5 gap-y-3 sm:grid-cols-3 xl:grid-cols-4">
    {entries.map(([label, value]) => <div key={label} className="min-w-0">
      <dt className="text-xs text-[#8B949E]">{label}</dt>
      <dd className="mt-1 break-words font-mono text-sm text-[#E6EDF3]">{typeof value === "number" || value === null ? formatNumber(value) : value}</dd>
    </div>)}
  </dl>;
}

function BoxPlot({ numeric }: { numeric: NumericProfile }) {
  const scale = Math.max(Math.abs(numeric.minimum), Math.abs(numeric.maximum)) || 1;
  const span = numeric.maximum / scale - numeric.minimum / scale;
  const pos = (n: number) => span ? Math.min(100, Math.max(0, 100 * (n / scale - numeric.minimum / scale) / span)) : 50;
  const left = pos(numeric.lower_whisker);
  const right = pos(numeric.upper_whisker);
  const q1 = pos(numeric.q1);
  const q3 = pos(numeric.q3);
  return <figure className="rounded-md border border-[#263242] bg-[#0D1218] p-4">
    <figcaption className="text-sm font-medium text-[#E6EDF3]">Box plot · finite values</figcaption>
    <div role="img" aria-label={`Minimum ${numeric.minimum}, first quartile ${numeric.q1}, median ${numeric.median}, third quartile ${numeric.q3}, maximum ${numeric.maximum}; ${numeric.outlier_count} IQR outliers`} className="relative mx-2 my-5 h-14">
      <div className="absolute top-7 h-px bg-sky-400/80" style={{left: `${left}%`, width: `${right-left}%`}} />
      {[left, right].map((x, i) => <div key={i} className="absolute top-4 h-6 w-px bg-sky-400" style={{left: `${x}%`}} />)}
      <div title={`Q1: ${formatNumber(numeric.q1)} · Q3: ${formatNumber(numeric.q3)}`} className="absolute top-2 h-10 min-w-px rounded-sm border border-sky-400 bg-sky-400/20" style={{left: `${q1}%`, width: `${q3-q1}%`}} />
      <div title={`Median: ${formatNumber(numeric.median)}`} className="absolute top-2 h-10 w-0.5 bg-sky-100" style={{left: `${pos(numeric.median)}%`}} />
      {numeric.outlier_sample.map((x, i) => <span key={i} title={`IQR candidate: ${formatNumber(x)}`} className="absolute top-[25px] h-1.5 w-1.5 -translate-x-1/2 rounded-full bg-amber-400" style={{left: `${pos(x)}%`}} />)}
    </div>
    <div className="flex justify-between text-xs font-mono text-[#9BA5B1]"><span>{formatNumber(numeric.minimum)}</span><span>{formatNumber(numeric.maximum)}</span></div>
    <p className="mt-3 text-xs leading-relaxed text-[#8B949E]">Whiskers show observed values within the 1.5 × IQR fences. Up to 20 IQR candidates shown; overlapping points may coincide. {numeric.iqr_assessed ? "" : "IQR not assessed for fewer than four finite values."}</p>
  </figure>;
}

export function ProfileColumnDetail({ column }: { column: ColumnProfile }) {
  const n = column.numeric, cat = column.categorical, d = column.datetime, t = column.text;
  return <div className="space-y-5 border-t border-[#263242] bg-[#101720] p-4 sm:p-5">
    <div>
      <p className="mb-3 text-xs text-[#9BA5B1]">{column.detection_reason} · {column.raw_dtype}</p>
      <StatGrid entries={[
        ["Null", column.null_count], ["Empty strings", column.empty_count],
        ["Whitespace only", column.whitespace_only_count], ["Padded strings", column.whitespace_count],
        ["Distinct non-missing", column.distinct_count], ["Dominant share", `${formatNumber(column.dominant_percent)}%`],
        ["Non-finite", column.non_finite_count], ["Potential invalid", column.invalid_count],
        ["Minority type/pattern", column.mixed_type_count], ["Case/space variants", column.format_variant_count],
        ["Placeholder-like", column.suspicious_count], ["Identifier candidate", column.identifier_candidate ? "Yes" : "No"],
      ]} />
      {column.mixed_types.length > 0 && <p className="mt-3 text-xs text-[#9BA5B1]">Representations: {column.mixed_types.join(", ")}</p>}
    </div>
    {n && <div className="space-y-4">
      <h4 className="text-sm font-semibold">Numerical distribution</h4>
      <StatGrid entries={[
        ["Finite values", n.finite_count], ["Mean", n.mean], ["Median", n.median],
        ["Mode (up to 5)", n.mode.length ? n.mode.map(formatNumber).join(", ") + (n.mode_tie_count > 5 ? "…" : "") : "No repeated value"],
        ["Sample std. dev.", n.std], ["Sample variance", n.variance],
        ["Minimum", n.minimum], ["Maximum", n.maximum], ["Range", n.range],
        ["Q1", n.q1], ["Q3", n.q3], ["IQR", n.iqr], ["Skewness", n.skewness], ["Excess kurtosis", n.kurtosis],
        ["IQR candidates", n.iqr_assessed ? n.outlier_count : "Not assessed"],
        ["Z-score candidates", n.zscore_assessed ? n.zscore_outlier_count : "Not assessed"],
        ["Unique candidates (union)", n.either_outlier_count],
      ]} />
      <BoxPlot numeric={n} />
      <p className="text-xs text-[#8B949E]">Z-score flags |z| &gt; 3 using population standard deviation; skewness and excess kurtosis use bias-adjusted sample estimates. Missing and non-finite values are excluded.</p>
    </div>}
    {!n && column.semantic_type === "numerical" && <p className="text-xs text-[#9BA5B1]">No finite numerical values available.</p>}
    {cat && <div className="space-y-3">
      <h4 className="text-sm font-semibold">Category frequency <span className="ml-2 text-xs font-normal text-[#8B949E]">{cat.unique_categories} distinct{cat.high_cardinality ? " · high cardinality" : ""}</span></h4>
      <p className="text-xs text-[#9BA5B1]">Top 15 categories by frequency, among non-missing observations. Long labels are shortened for display.{cat.most_frequent ? ` Most frequent: ${String(cat.most_frequent.value)}.` : ""}</p>
      <div className="space-y-2">{cat.frequencies.map((f, i) => <div key={i} className="grid grid-cols-[minmax(72px,1fr)_2fr_80px] items-center gap-3 text-xs">
        <span className="truncate" title={String(f.value)}>{String(f.value)}</span>
        <div className="h-2 rounded bg-[#263242]" title={`${f.count} records (${f.percent}%)`}><div className="h-full rounded bg-sky-400/80" style={{width:`${f.percent}%`}} /></div>
        <span className="text-right font-mono text-[#9BA5B1]">{formatNumber(f.count)} · {formatNumber(f.percent)}%</span>
      </div>)}</div>
      {cat.other_count > 0 && <p className="text-xs text-[#9BA5B1]">Other categories: {formatNumber(cat.other_count)} observations.</p>}
    </div>}
    {d && <div className="space-y-3"><h4 className="text-sm font-semibold">Date range</h4>
      <StatGrid entries={[["Earliest", d.earliest], ["Latest", d.latest], ["Range (days)", d.range_days], ["Valid dates", d.valid_count], ["Potential invalid dates", d.invalid_count]]} />
      <p className="text-xs text-[#8B949E]">{d.interpretation}</p>
    </div>}
    {t && <div className="space-y-3"><h4 className="text-sm font-semibold">Text statistics</h4>
      <StatGrid entries={[["Average length", t.average_length], ["Minimum length", t.minimum_length], ["Maximum length", t.maximum_length], ["Empty strings", t.empty_strings]]} />
    </div>}
  </div>;
}
