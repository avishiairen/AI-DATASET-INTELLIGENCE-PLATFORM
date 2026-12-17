import type { ReactNode } from "react";
import { Database, FileSpreadsheet, Plus, Server } from "lucide-react";
import type { DatasetListItem } from "../../types/dataset";
import { formatBytes } from "./SemanticTypeBadge";

interface PipelineStage {
  id: string;
  step: string;
  label: string;
  status: "active" | "pending";
  phaseTag: string;
}

const PIPELINE_STAGES: PipelineStage[] = [
  { id: "overview", step: "01", label: "Upload & Overview", status: "active", phaseTag: "Phase 1" },
  { id: "profiling", step: "02", label: "Data Profiling", status: "active", phaseTag: "Phase 2" },
  { id: "cleaning", step: "03", label: "Data Cleaning", status: "pending", phaseTag: "Phase 3" },
  { id: "preprocessing", step: "04", label: "Preprocessing", status: "pending", phaseTag: "Phase 3" },
  { id: "eda", step: "05", label: "Exploratory Analysis", status: "pending", phaseTag: "Phase 4" },
  { id: "relationships", step: "06", label: "Relationships", status: "pending", phaseTag: "Phase 4" },
  { id: "ai", step: "07", label: "AI Insights", status: "pending", phaseTag: "Phase 5" },
  { id: "export", step: "08", label: "Export & Reports", status: "pending", phaseTag: "Phase 6" },
];

interface AppShellProps {
  apiStatus: "checking" | "online" | "offline";
  datasets: DatasetListItem[];
  activeDatasetId: string | null;
  onSelectDataset: (datasetId: string) => void;
  onNewUpload: () => void;
  activeStage: "overview" | "profiling";
  onSelectStage: (stage: string) => void;
  children: ReactNode;
}

export function AppShell({
  apiStatus,
  datasets,
  activeDatasetId,
  onSelectDataset,
  onNewUpload,
  activeStage,
  onSelectStage,
  children,
}: AppShellProps) {
  return (
    <div className="flex min-h-screen flex-col bg-[#0B0F14] text-[#E6EDF3]">
      {/* Top workspace bar */}
      <header className="sticky top-0 z-30 flex h-13 items-center justify-between border-b border-[#212832] bg-[#0E1319]/95 px-4 backdrop-blur-sm lg:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-7 w-7 items-center justify-center rounded-md border border-[#2A3441] bg-[#141B24] text-sky-400">
            <Database className="h-4 w-4" />
          </div>
          <div className="flex items-baseline gap-2.5">
            <span className="text-sm font-semibold tracking-tight text-[#E6EDF3]">
              AI Dataset Intelligence
            </span>
            <span className="hidden rounded border border-[#25303D] bg-[#141A22] px-1.5 py-0.5 font-mono text-[10px] text-[#8B949E] sm:inline-block">
              PHASE 2 · PROFILING
            </span>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div
            className="flex items-center gap-1.5 rounded-md border border-[#212832] bg-[#121820] px-2.5 py-1 text-xs"
            title="FastAPI Backend Connectivity"
          >
            <Server className="h-3.5 w-3.5 text-[#8B949E]" />
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                apiStatus === "online"
                  ? "bg-emerald-400"
                  : apiStatus === "offline"
                    ? "bg-rose-400"
                    : "bg-amber-400"
              }`}
            />
            <span className="text-[#9BA5B1]">
              {apiStatus === "online"
                ? "API Connected"
                : apiStatus === "offline"
                  ? "API Offline"
                  : "Connecting..."}
            </span>
          </div>

          <button
            type="button"
            onClick={onNewUpload}
            className="inline-flex items-center gap-1.5 rounded-md border border-sky-500/40 bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-200 transition hover:bg-sky-500/25"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Upload Dataset</span>
          </button>
        </div>
      </header>

      <div className="flex flex-1 flex-col lg:flex-row">
        {/* Left Navigation Rail */}
        <aside className="w-full shrink-0 border-b border-[#212832] bg-[#0D1218] p-4 lg:w-64 lg:border-b-0 lg:border-r">
          <div className="space-y-6">
            <div>
              <p className="mb-2 px-2 text-[11px] font-medium uppercase tracking-wider text-[#6E7885]">
                Analysis Pipeline
              </p>
              <nav className="space-y-0.5" aria-label="Workspace pipeline">
                {PIPELINE_STAGES.map((stage) => {
                  const isActive = stage.status === "active";
                  const selected = stage.id === activeStage;
                  return (
                    <button
                      type="button"
                      key={stage.id}
                      disabled={!isActive || (stage.id === "profiling" && !activeDatasetId)}
                      aria-current={selected ? "page" : undefined}
                      onClick={() => onSelectStage(stage.id)}
                      className={`flex w-full items-center justify-between rounded-md px-2.5 py-1.5 text-xs ${
                        selected
                          ? "border border-[#263242] bg-[#151D27] font-medium text-[#E6EDF3]"
                          : isActive ? "text-[#9BA5B1] hover:bg-[#151D27] disabled:opacity-50" : "cursor-not-allowed text-[#5F6975]"
                      }`}
                      title={
                        isActive
                          ? "Open workspace stage"
                          : `Scheduled for ${stage.phaseTag} (not yet implemented)`
                      }
                    >
                      <span className="flex items-center gap-2">
                        <span className="font-mono text-[10px] text-[#6E7885]">
                          {stage.step}
                        </span>
                        <span>{stage.label}</span>
                      </span>
                      {!isActive && (
                        <span className="rounded bg-[#141A21] px-1.5 py-0.5 font-mono text-[9px] text-[#5B6571]">
                          {stage.phaseTag}
                        </span>
                      )}
                    </button>
                  );
                })}
              </nav>
            </div>

            <div>
              <div className="mb-2 flex items-center justify-between px-2">
                <p className="text-[11px] font-medium uppercase tracking-wider text-[#6E7885]">
                  Workspace Datasets
                </p>
                <span className="font-mono text-[11px] text-[#6E7885]">
                  {datasets.length}
                </span>
              </div>

              {datasets.length === 0 ? (
                <p className="px-2 text-xs text-[#68727E]">
                  No datasets uploaded yet.
                </p>
              ) : (
                <ul className="space-y-1">
                  {datasets.map((item) => {
                    const selected = item.dataset_id === activeDatasetId;
                    return (
                      <li key={item.dataset_id}>
                        <button
                          type="button"
                          onClick={() => onSelectDataset(item.dataset_id)}
                          className={`w-full rounded-md border px-2.5 py-2 text-left transition ${
                            selected
                              ? "border-sky-500/40 bg-[#141D28] text-[#E6EDF3]"
                              : "border-transparent bg-transparent text-[#9BA5B1] hover:border-[#212832] hover:bg-[#121820]"
                          }`}
                        >
                          <div className="flex items-center gap-2">
                            <FileSpreadsheet className="h-3.5 w-3.5 shrink-0 text-[#7A8592]" />
                            <span className="truncate text-xs font-medium">
                              {item.original_filename}
                            </span>
                          </div>
                          <div className="mt-1 flex items-center justify-between pl-5 font-mono text-[10px] text-[#6E7885]">
                            <span>
                              {item.row_count.toLocaleString()} × {item.column_count}
                            </span>
                            <span>{formatBytes(item.file_size_bytes)}</span>
                          </div>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </div>
        </aside>

        {/* Main Workspace Content */}
        <main className="min-w-0 flex-1 p-4 lg:p-6">{children}</main>
      </div>
    </div>
  );
}
