import { useCallback, useRef, useState, type DragEvent } from "react";
import { AlertCircle, FileUp, Loader2, ShieldCheck } from "lucide-react";

const ACCEPTED_EXTENSIONS = [".csv", ".xlsx", ".xls"];

interface DatasetUploadZoneProps {
  isUploading: boolean;
  errorMessage: string | null;
  onUpload: (file: File, sheetName?: string) => Promise<void>;
}

export function DatasetUploadZone({
  isUploading,
  errorMessage,
  onUpload,
}: DatasetUploadZoneProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [sheetName, setSheetName] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  const validateAndStageFile = useCallback(
    async (file: File) => {
      setLocalError(null);
      const lower = file.name.toLowerCase();
      const valid = ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext));
      if (!valid) {
        setLocalError(
          `Unsupported file format for "${file.name}". Please upload a .csv, .xlsx, or .xls file.`,
        );
        return;
      }
      if (file.size === 0) {
        setLocalError(`"${file.name}" is 0 bytes and cannot be parsed.`);
        return;
      }

      setSelectedFile(file);
      const isExcel = lower.endsWith(".xlsx") || lower.endsWith(".xls");
      await onUpload(file, isExcel && sheetName.trim() ? sheetName.trim() : undefined);
    },
    [onUpload, sheetName],
  );

  const handleDrop = async (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    if (isUploading) return;
    const file = event.dataTransfer.files?.[0];
    if (file) {
      await validateAndStageFile(file);
    }
  };

  const activeError = localError || errorMessage;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="space-y-1.5">
        <h1 className="text-xl font-semibold tracking-tight text-[#E6EDF3]">
          Dataset Ingestion & Structural Inspection
        </h1>
        <p className="max-w-2xl text-sm text-[#8B949E]">
          Upload a CSV or Excel workbook to parse its structure, detect column types,
          and inspect raw records. Your original file is stored unchanged.
        </p>
      </div>

      {/* Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!isUploading) setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`rounded-lg border border-dashed transition ${
          isDragging
            ? "border-sky-400 bg-sky-500/10"
            : "border-[#2B3544] bg-[#11161D] hover:border-[#3A475A]"
        } p-8 text-center`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".csv,.xlsx,.xls"
          className="hidden"
          onChange={async (e) => {
            const file = e.target.files?.[0];
            if (file) {
              await validateAndStageFile(file);
            }
            e.target.value = "";
          }}
        />

        <div className="mx-auto flex max-w-md flex-col items-center">
          <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-md border border-[#26303D] bg-[#161D26] text-[#9BA5B1]">
            {isUploading ? (
              <Loader2 className="h-5 w-5 animate-spin text-sky-400" />
            ) : (
              <FileUp className="h-5 w-5" />
            )}
          </div>

          <p className="text-sm font-medium text-[#E6EDF3]">
            {isUploading
              ? `Parsing ${selectedFile?.name ?? "dataset"}...`
              : "Drop a CSV or Excel file here"}
          </p>
          <p className="mt-1 text-xs text-[#8B949E]">
            Supports <span className="font-mono text-[#B1BAC4]">.csv</span> (auto-detected
            encoding &amp; delimiter),{" "}
            <span className="font-mono text-[#B1BAC4]">.xlsx</span>, and{" "}
            <span className="font-mono text-[#B1BAC4]">.xls</span> up to 50 MB.
          </p>

          <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
            <button
              type="button"
              disabled={isUploading}
              onClick={() => inputRef.current?.click()}
              className="rounded-md bg-[#E6EDF3] px-4 py-2 text-xs font-semibold text-[#0B0F14] transition hover:bg-white disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isUploading ? "Uploading..." : "Select Dataset File"}
            </button>

            <input
              type="text"
              value={sheetName}
              onChange={(e) => setSheetName(e.target.value)}
              placeholder="Optional Excel sheet name"
              disabled={isUploading}
              className="w-48 rounded-md border border-[#27313F] bg-[#0C1016] px-3 py-2 text-xs text-[#E6EDF3] placeholder-[#5F6975] focus:border-sky-500/60 focus:outline-none"
            />
          </div>
        </div>
      </div>

      {activeError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-md border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-xs text-rose-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <div>
            <p className="font-medium">Upload failed</p>
            <p className="mt-0.5 text-rose-200/85">{activeError}</p>
          </div>
        </div>
      )}

      {/* Phase 1 Guarantees */}
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-md border border-[#1E2530] bg-[#10151C] p-4">
          <div className="flex items-center gap-2 text-xs font-medium text-[#D2DAE2]">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
            <span>Raw File Preservation</span>
          </div>
          <p className="mt-1.5 text-xs leading-relaxed text-[#7E8894]">
            Uploaded bytes are archived immutably before parsing so original records are
            never overwritten.
          </p>
        </div>

        <div className="rounded-md border border-[#1E2530] bg-[#10151C] p-4">
          <p className="text-xs font-medium text-[#D2DAE2]">Semantic Type Inference</p>
          <p className="mt-1.5 text-xs leading-relaxed text-[#7E8894]">
            Classifies numerical, categorical, datetime, text, and boolean columns with
            explicit detection rationale.
          </p>
        </div>

        <div className="rounded-md border border-[#1E2530] bg-[#10151C] p-4">
          <p className="text-xs font-medium text-[#D2DAE2]">Verified Schema &amp; Preview</p>
          <p className="mt-1.5 text-xs leading-relaxed text-[#7E8894]">
            Inspect exact dimensions, null counts, unique counts, and paginated rows
            directly from Pandas.
          </p>
        </div>
      </div>
    </div>
  );
}
