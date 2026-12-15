import type { SemanticType } from "../../types/dataset";

const TYPE_STYLES: Record<
  SemanticType,
  { label: string; shortLabel: string; classes: string }
> = {
  numerical: {
    label: "Numerical",
    shortLabel: "NUM",
    classes: "border-sky-500/30 bg-sky-500/10 text-sky-300",
  },
  categorical: {
    label: "Categorical",
    shortLabel: "CAT",
    classes: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  },
  datetime: {
    label: "Datetime",
    shortLabel: "DATE",
    classes: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  },
  text: {
    label: "Text",
    shortLabel: "TEXT",
    classes: "border-slate-500/35 bg-slate-500/10 text-slate-300",
  },
  boolean: {
    label: "Boolean",
    shortLabel: "BOOL",
    classes: "border-violet-500/30 bg-violet-500/10 text-violet-300",
  },
};

interface SemanticTypeBadgeProps {
  type: SemanticType;
  compact?: boolean;
}

export function SemanticTypeBadge({ type, compact = false }: SemanticTypeBadgeProps) {
  const style = TYPE_STYLES[type];
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[11px] font-medium tracking-tight ${style.classes}`}
    >
      {compact ? style.shortLabel : style.label}
    </span>
  );
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  const mb = kb / 1024;
  return `${mb.toFixed(2)} MB`;
}
