import { useCallback, useEffect, useState } from "react";
import { Activity, AlertCircle, ChartNoAxesColumnIncreasing, Columns3, FileDown, Loader2, Network, Sparkles, Lightbulb, Table2 } from "lucide-react";
import { ApiError } from "../api/client";
import {
  checkHealth,
  getDataset,
  getDatasetPreview,
  listDatasets,
  selectExcelSheet,
  uploadDataset,
} from "../api/datasets";
import type {
  DatasetListItem,
  DatasetMetadata,
  DatasetPreviewResponse,
} from "../types/dataset";
import { ColumnSchemaTable } from "../components/dataset/ColumnSchemaTable";
import { DataPreviewTable } from "../components/dataset/DataPreviewTable";
import { DatasetInsightsPanel } from "../components/dataset/DatasetInsightsPanel";
import { DatasetEdaPanel } from "../components/dataset/DatasetEdaPanel";
import { DatasetCleaningPanel } from "../components/dataset/DatasetCleaningPanel";
import { DatasetProfilePanel } from "../components/dataset/DatasetProfilePanel";
import { DatasetOverview } from "../components/dataset/DatasetOverview";
import { AppShell } from "../components/layout/AppShell";
import { DatasetUploadZone } from "../components/upload/DatasetUploadZone";

type WorkspaceTab = "preview" | "schema" | "profile" | "cleaning" | "eda" | "relationships" | "ai" | "export";

export function WorkspacePage() {
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");
  const [datasets, setDatasets] = useState<DatasetListItem[]>([]);
  const [activeDataset, setActiveDataset] = useState<DatasetMetadata | null>(null);
  const [preview, setPreview] = useState<DatasetPreviewResponse | null>(null);
  const [showUploadView, setShowUploadView] = useState(true);
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("preview");

  const [isUploading, setIsUploading] = useState(false);
  const [isLoadingDataset, setIsLoadingDataset] = useState(false);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const [isSwitchingSheet, setIsSwitchingSheet] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const refreshDatasetList = useCallback(async () => {
    try {
      const items = await listDatasets();
      setDatasets(items);
    } catch {
      // Handled by apiStatus indicator
    }
  }, []);

  useEffect(() => {
    let active = true;
    async function init() {
      try {
        await checkHealth();
        if (!active) return;
        setApiStatus("online");
        await refreshDatasetList();
      } catch {
        if (!active) return;
        setApiStatus("offline");
      }
    }
    void init();
    return () => {
      active = false;
    };
  }, [refreshDatasetList]);

  const handleUpload = useCallback(
    async (file: File, sheetName?: string) => {
      setIsUploading(true);
      setErrorMessage(null);
      try {
        const result = await uploadDataset(file, { sheetName, previewLimit: 100 });
        setActiveDataset(result.dataset);
        setPreview(result.preview);
        setShowUploadView(false);
        setActiveTab("profile");
        await refreshDatasetList();
      } catch (err) {
        const msg =
          err instanceof ApiError
            ? err.message
            : "Could not reach the backend server. Ensure FastAPI is running on port 8000.";
        setErrorMessage(msg);
      } finally {
        setIsUploading(false);
      }
    },
    [refreshDatasetList],
  );

  const handleSelectDataset = useCallback(async (datasetId: string) => {
    setIsLoadingDataset(true);
    setErrorMessage(null);
    setShowUploadView(false);
    try {
      const [meta, prev] = await Promise.all([
        getDataset(datasetId),
        getDatasetPreview(datasetId, 0, 100),
      ]);
      setActiveDataset(meta);
      setPreview(prev);
      setActiveTab("preview");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to load dataset.");
    } finally {
      setIsLoadingDataset(false);
    }
  }, []);

  const handlePageChange = useCallback(
    async (offset: number, limit: number) => {
      if (!activeDataset) return;
      setIsLoadingPreview(true);
      setErrorMessage(null);
      try {
        const nextPreview = await getDatasetPreview(activeDataset.dataset_id, offset, limit);
        setPreview(nextPreview);
      } catch (err) {
        setErrorMessage(
          err instanceof Error ? err.message : "Failed to load preview page.",
        );
      } finally {
        setIsLoadingPreview(false);
      }
    },
    [activeDataset],
  );

  const handleSelectSheet = useCallback(
    async (sheetName: string) => {
      if (!activeDataset) return;
      setIsSwitchingSheet(true);
      setErrorMessage(null);
      try {
        const result = await selectExcelSheet(activeDataset.dataset_id, sheetName, 100);
        setActiveDataset(result.dataset);
        setPreview(result.preview);
        await refreshDatasetList();
      } catch (err) {
        setErrorMessage(
          err instanceof Error ? err.message : "Failed to switch Excel worksheet.",
        );
      } finally {
        setIsSwitchingSheet(false);
      }
    },
    [activeDataset, refreshDatasetList],
  );

  return (
    <AppShell
      apiStatus={apiStatus}
      datasets={datasets}
      activeDatasetId={showUploadView ? null : activeDataset?.dataset_id ?? null}
      onSelectDataset={(id) => void handleSelectDataset(id)}
      activeStage={showUploadView ? "overview" : activeTab === "profile" ? "profiling" : activeTab === "cleaning" || activeTab === "eda" || activeTab === "relationships" || activeTab === "ai" || activeTab === "export" ? activeTab : "overview"}
      onSelectStage={(stage) => {
        if (stage === "overview") setActiveTab("preview");
        else if (activeDataset) { setShowUploadView(false); setActiveTab(stage === "cleaning" || stage === "eda" || stage === "relationships" || stage === "ai" || stage === "export" ? stage : "profile"); }
      }}
      onNewUpload={() => {
        setErrorMessage(null);
        setShowUploadView(true);
      }}
    >
      {apiStatus === "offline" && (
        <div
          role="alert"
          className="mb-5 flex items-start gap-2.5 rounded-md border border-amber-500/35 bg-amber-500/10 px-4 py-3 text-xs text-amber-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <div>
            <p className="font-medium">Backend API unreachable</p>
            <p className="mt-0.5 text-amber-200/80">
              Start the FastAPI backend with{" "}
              <code className="rounded bg-black/30 px-1 py-0.5 font-mono">
                uv run uvicorn app.main:app --reload
              </code>{" "}
              inside <code className="font-mono">backend/</code>.
            </p>
          </div>
        </div>
      )}

      {showUploadView || (!activeDataset && !isLoadingDataset) ? (
        <DatasetUploadZone
          isUploading={isUploading}
          errorMessage={errorMessage}
          onUpload={handleUpload}
        />
      ) : isLoadingDataset || !activeDataset || !preview ? (
        <div className="flex h-64 items-center justify-center gap-2 text-xs text-[#8B949E]">
          <Loader2 className="h-4 w-4 animate-spin text-sky-400" />
          <span>Loading dataset...</span>
        </div>
      ) : (
        <div className="space-y-5">
          <DatasetOverview
            dataset={activeDataset}
            isSwitchingSheet={isSwitchingSheet}
            onSelectSheet={handleSelectSheet}
          />

          {errorMessage && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-md border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-xs text-rose-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              <span>{errorMessage}</span>
            </div>
          )}

          {/* Workspace tabs */}
          <div className="flex items-center justify-between border-b border-[#212832]">
            <div className="flex flex-wrap gap-1" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "preview"}
                onClick={() => setActiveTab("preview")}
                className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-medium transition ${
                  activeTab === "preview"
                    ? "border-sky-400 text-[#E6EDF3]"
                    : "border-transparent text-[#8B949E] hover:text-[#D2DAE2]"
                }`}
              >
                <Table2 className="h-3.5 w-3.5" />
                <span>Data Preview</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "schema"}
                onClick={() => setActiveTab("schema")}
                className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-medium transition ${
                  activeTab === "schema"
                    ? "border-sky-400 text-[#E6EDF3]"
                    : "border-transparent text-[#8B949E] hover:text-[#D2DAE2]"
                }`}
              >
                <Columns3 className="h-3.5 w-3.5" />
                <span>Column Schema ({activeDataset.column_count})</span>
              </button>
              <button type="button" role="tab" aria-selected={activeTab === "profile"}
                onClick={() => setActiveTab("profile")}
                className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-medium transition ${activeTab === "profile" ? "border-sky-400 text-[#E6EDF3]" : "border-transparent text-[#8B949E] hover:text-[#D2DAE2]"}`}>
                <Activity className="h-3.5 w-3.5" /> Data Profiling
              </button>
              <button type="button" role="tab" aria-selected={activeTab === "cleaning"}
                onClick={() => setActiveTab("cleaning")}
                className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-medium transition ${activeTab === "cleaning" ? "border-sky-400 text-[#E6EDF3]" : "border-transparent text-[#8B949E] hover:text-[#D2DAE2]"}`}>
                <Sparkles className="h-3.5 w-3.5" /> Cleaning & Preprocessing
              </button>
              <button type="button" role="tab" aria-selected={activeTab === "eda"}
                onClick={() => setActiveTab("eda")}
                className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-medium transition ${activeTab === "eda" ? "border-sky-400 text-[#E6EDF3]" : "border-transparent text-[#8B949E] hover:text-[#D2DAE2]"}`}>
                <ChartNoAxesColumnIncreasing className="h-3.5 w-3.5" /> Exploratory Analysis
              </button>
              <button type="button" role="tab" aria-selected={activeTab === "relationships"}
                onClick={() => setActiveTab("relationships")}
                className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-medium transition ${activeTab === "relationships" ? "border-sky-400 text-[#E6EDF3]" : "border-transparent text-[#8B949E] hover:text-[#D2DAE2]"}`}>
                <Network className="h-3.5 w-3.5" /> Relationships
              </button>
              <button type="button" role="tab" aria-selected={activeTab === "ai"}
                onClick={() => setActiveTab("ai")}
                className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-medium transition ${activeTab === "ai" ? "border-sky-400 text-[#E6EDF3]" : "border-transparent text-[#8B949E] hover:text-[#D2DAE2]"}`}>
                <Lightbulb className="h-3.5 w-3.5" /> AI Insights
              </button>
              <button type="button" role="tab" aria-selected={activeTab === "export"}
                onClick={() => setActiveTab("export")}
                className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-medium transition ${activeTab === "export" ? "border-sky-400 text-[#E6EDF3]" : "border-transparent text-[#8B949E] hover:text-[#D2DAE2]"}`}>
                <FileDown className="h-3.5 w-3.5" /> Export & Reports
              </button>
            </div>
          </div>

          {activeTab === "preview" ? (
            <DataPreviewTable
              columnsMeta={activeDataset.columns}
              preview={preview}
              isLoading={isLoadingPreview}
              onPageChange={handlePageChange}
            />
          ) : activeTab === "profile" ? (
            <DatasetProfilePanel key={`${activeDataset.dataset_id}:${activeDataset.active_sheet ?? ""}`} dataset={activeDataset} />
          ) : activeTab === "cleaning" ? (
            <DatasetCleaningPanel key={`${activeDataset.dataset_id}:${activeDataset.active_sheet ?? ""}`} dataset={activeDataset} />
          ) : activeTab === "eda" || activeTab === "relationships" ? (
            <DatasetEdaPanel key={`${activeDataset.dataset_id}:${activeDataset.active_sheet ?? ""}:${activeTab}`} dataset={activeDataset} stage={activeTab} />
          ) : activeTab === "ai" || activeTab === "export" ? (
            <DatasetInsightsPanel key={`${activeDataset.dataset_id}:${activeDataset.active_sheet ?? ""}:${activeTab}`} dataset={activeDataset} stage={activeTab} />
          ) : (
            <ColumnSchemaTable
              columns={activeDataset.columns}
              totalRows={activeDataset.row_count}
            />
          )}
        </div>
      )}
    </AppShell>
  );
}
