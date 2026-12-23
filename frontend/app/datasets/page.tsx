"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState, type ChangeEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  Loader2,
  Sparkles,
  Upload,
} from "lucide-react";

import { EmptyState } from "@/components/common/EmptyState";
import { ProjectSelector } from "@/components/common/ProjectSelector";
import {
  cleanDataset,
  fetchDatasetPreview,
  fetchResearchDatasets,
  fetchResearchProjects,
  uploadDatasetCsv,
} from "@/services/api";
import type {
  DatasetCleanPayload,
  DatasetCleanResponse,
  DatasetPreviewResponse,
  DatasetRecord,
  ResearchProject,
} from "@/types";

function DatasetsContent() {
  const searchParams = useSearchParams();
  const initialId = Number(searchParams.get("projectId")) || null;

  const [projects, setProjects] = useState<ResearchProject[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(initialId);
  const [datasets, setDatasets] = useState<DatasetRecord[]>([]);
  const [activeDatasetId, setActiveDatasetId] = useState<number | null>(null);
  const [preview, setPreview] = useState<DatasetPreviewResponse | null>(null);
  const [showingCleaned, setShowingCleaned] = useState(false);

  const [missingStrategy, setMissingStrategy] =
    useState<DatasetCleanPayload["missing_strategy"]>("median");
  const [removeDuplicates, setRemoveDuplicates] = useState(true);
  const [convertTypes, setConvertTypes] = useState(true);
  const [cleanResult, setCleanResult] = useState<DatasetCleanResponse | null>(null);

  const [loadingProjects, setLoadingProjects] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [cleaning, setCleaning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    fetchResearchProjects()
      .then((list) => {
        setProjects(list);
        if (!initialId && list.length > 0) setSelectedId(list[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load projects."))
      .finally(() => setLoadingProjects(false));
  }, [initialId]);

  const loadDatasets = useCallback(async (projectId: number) => {
    setError(null);
    try {
      const list = await fetchResearchDatasets(projectId);
      setDatasets(list);
      if (list.length > 0) {
        setActiveDatasetId((prev) =>
          prev && list.some((d) => d.id === prev) ? prev : list[0].id
        );
      } else {
        setActiveDatasetId(null);
        setPreview(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load datasets.");
    }
  }, []);

  useEffect(() => {
    if (selectedId) {
      setCleanResult(null);
      void loadDatasets(selectedId);
    }
  }, [selectedId, loadDatasets]);

  useEffect(() => {
    if (!activeDatasetId) return;
    fetchDatasetPreview(activeDatasetId, 15, showingCleaned)
      .then(setPreview)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to preview dataset."));
  }, [activeDatasetId, showingCleaned]);

  const handleUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !selectedId) return;
    setError(null);
    setSuccess(null);
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setError("Please select a valid CSV (.csv) file.");
      return;
    }
    setUploading(true);
    try {
      const record = await uploadDatasetCsv(selectedId, file);
      setSuccess(`Uploaded "${record.original_filename}" (${record.row_count} rows, ${record.column_count} columns).`);
      setActiveDatasetId(record.id);
      setShowingCleaned(false);
      setCleanResult(null);
      await loadDatasets(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV upload failed.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleClean = async () => {
    if (!activeDatasetId || !selectedId) return;
    setCleaning(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await cleanDataset(activeDatasetId, {
        missing_strategy: missingStrategy,
        remove_duplicates: removeDuplicates,
        convert_types: convertTypes,
      });
      setCleanResult(res);
      setShowingCleaned(true);
      setSuccess("Dataset cleaned and saved separately. Original CSV preserved untouched.");
      await loadDatasets(selectedId);
      const updatedPrev = await fetchDatasetPreview(activeDatasetId, 15, true);
      setPreview(updatedPrev);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Dataset cleaning failed.");
    } finally {
      setCleaning(false);
    }
  };

  const activeDataset = datasets.find((d) => d.id === activeDatasetId) ?? null;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Dataset Management &amp; Cleaning
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Upload validated CSV datasets, inspect missing values and duplicates, and run auditable Pandas/NumPy cleaning while preserving the original file.
        </p>
      </div>

      <ProjectSelector
        projects={projects}
        selectedId={selectedId}
        onSelect={setSelectedId}
        loading={loadingProjects}
      />

      {error ? (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      ) : null}

      {success ? (
        <div role="status" className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
          <span>{success}</span>
        </div>
      ) : null}

      {selectedId ? (
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-dashed border-blue-200 bg-blue-50/40 p-5">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Upload CSV Dataset</h2>
            <p className="mt-0.5 text-xs text-slate-600">
              Validated server-side with size limit and safe UUID filenames.
            </p>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-blue-700">
            {uploading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Uploading...
              </>
            ) : (
              <>
                <Upload className="h-4 w-4" />
                Choose CSV File
              </>
            )}
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={handleUpload}
              disabled={uploading}
              className="hidden"
            />
          </label>
        </section>
      ) : null}

      {datasets.length === 0 ? (
        <EmptyState
          icon={<Database className="h-6 w-6" />}
          title="No datasets uploaded yet"
          description="Upload a CSV file above to inspect column types, missing values, duplicates, and run cleaning operations."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <section className="space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">
              Uploaded Datasets ({datasets.length})
            </h2>
            {datasets.map((ds) => (
              <button
                key={ds.id}
                type="button"
                onClick={() => {
                  setActiveDatasetId(ds.id);
                  setShowingCleaned(false);
                  setCleanResult(null);
                }}
                className={`w-full rounded-xl border p-4 text-left transition-colors ${
                  ds.id === activeDatasetId
                    ? "border-blue-500 bg-blue-50/50 ring-1 ring-blue-200"
                    : "border-slate-200 bg-white hover:border-slate-300"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="truncate text-sm font-semibold text-slate-900">
                    {ds.original_filename}
                  </p>
                  {ds.cleaned_file_path ? (
                    <span className="shrink-0 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                      Cleaned
                    </span>
                  ) : null}
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {ds.row_count} rows · {ds.column_count} cols · {ds.duplicate_rows} duplicates
                </p>
                <p className="mt-0.5 text-[11px] text-slate-400">
                  {(ds.file_size_bytes / 1024).toFixed(1)} KB · Uploaded {new Date(ds.created_at).toLocaleDateString()}
                </p>
              </button>
            ))}
          </section>

          <section className="space-y-6 lg:col-span-2">
            {activeDataset ? (
              <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
                <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <Sparkles className="h-4 w-4 text-purple-600" />
                  Clean &amp; Preprocess Dataset
                </h2>
                <div className="mt-4 grid gap-4 sm:grid-cols-3">
                  <div>
                    <label
                      htmlFor="missing-strategy"
                      className="block text-xs font-medium text-slate-700"
                    >
                      Missing Values Strategy
                    </label>
                    <select
                      id="missing-strategy"
                      value={missingStrategy}
                      onChange={(e) =>
                        setMissingStrategy(
                          e.target.value as DatasetCleanPayload["missing_strategy"]
                        )
                      }
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                    >
                      <option value="none">Retain (none)</option>
                      <option value="drop_rows">Drop rows</option>
                      <option value="median">Median imputation</option>
                      <option value="mean">Mean imputation</option>
                      <option value="mode">Mode imputation</option>
                    </select>
                  </div>
                  <label className="flex items-center gap-2 pt-5 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      checked={removeDuplicates}
                      onChange={(e) => setRemoveDuplicates(e.target.checked)}
                      className="rounded border-slate-300 text-blue-600"
                    />
                    Remove duplicates
                  </label>
                  <label className="flex items-center gap-2 pt-5 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      checked={convertTypes}
                      onChange={(e) => setConvertTypes(e.target.checked)}
                      className="rounded border-slate-300 text-blue-600"
                    />
                    Safe type coercion
                  </label>
                </div>
                <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs text-slate-500">
                    Original CSV is always preserved separately from the cleaned file.
                  </p>
                  <button
                    type="button"
                    onClick={() => void handleClean()}
                    disabled={cleaning}
                    className="inline-flex items-center gap-2 rounded-xl bg-purple-600 px-4 py-2 text-sm font-semibold text-white hover:bg-purple-700 disabled:opacity-60"
                  >
                    {cleaning ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" />
                        Cleaning...
                      </>
                    ) : (
                      "Apply Cleaning"
                    )}
                  </button>
                </div>

                {cleanResult ? (
                  <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 text-xs text-emerald-900">
                    <p className="font-semibold">
                      Cleaning Summary: {cleanResult.cleaning_summary.original_row_count} →{" "}
                      {cleanResult.cleaning_summary.final_row_count} rows ·{" "}
                      {cleanResult.cleaning_summary.duplicate_rows_removed} duplicate(s) removed ·{" "}
                      {cleanResult.cleaning_summary.missing_values_handled} missing value(s) handled.
                    </p>
                    {cleanResult.cleaning_summary.transformations_performed.length > 0 ? (
                      <ul className="mt-2 list-disc space-y-0.5 pl-4">
                        {cleanResult.cleaning_summary.transformations_performed.map((t, idx) => (
                          <li key={`${idx}-${t}`}>{t}</li>
                        ))}
                      </ul>
                    ) : null}
                    {cleanResult.cleaning_summary.warnings_and_limitations.length > 0 ? (
                      <ul className="mt-2 list-disc space-y-0.5 pl-4 text-amber-800">
                        {cleanResult.cleaning_summary.warnings_and_limitations.map((w, idx) => (
                          <li key={`${idx}-${w}`}>{w}</li>
                        ))}
                      </ul>
                    ) : null}
                  </div>
                ) : null}
              </div>
            ) : null}

            {preview ? (
              <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold text-slate-900">
                      Preview: {preview.original_filename}
                    </h2>
                    <p className="text-xs text-slate-500">
                      {preview.row_count} rows · {preview.column_count} columns ·{" "}
                      {preview.showing_cleaned ? "Cleaned version" : "Original raw file"}
                    </p>
                  </div>
                  {activeDataset?.cleaned_file_path ? (
                    <div className="flex rounded-lg bg-slate-100 p-0.5 text-xs font-medium">
                      <button
                        type="button"
                        onClick={() => setShowingCleaned(false)}
                        className={`rounded-md px-3 py-1 ${!showingCleaned ? "bg-white text-slate-900 shadow-xs" : "text-slate-600"}`}
                      >
                        Original
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowingCleaned(true)}
                        className={`rounded-md px-3 py-1 ${showingCleaned ? "bg-white text-slate-900 shadow-xs" : "text-slate-600"}`}
                      >
                        Cleaned
                      </button>
                    </div>
                  ) : null}
                </div>

                <div className="mt-4 flex flex-wrap gap-2">
                  {preview.columns.map((col) => (
                    <span
                      key={col}
                      className="rounded-lg bg-slate-50 px-2.5 py-1 text-[11px] text-slate-700 ring-1 ring-inset ring-slate-200"
                    >
                      <strong>{col}</strong> · {preview.column_types[col]} ·{" "}
                      {preview.missing_values[col] ?? 0} missing ({preview.missing_percentages[col] ?? 0}%)
                    </span>
                  ))}
                </div>

                <div className="mt-4 overflow-x-auto rounded-xl border border-slate-200">
                  <table className="min-w-full divide-y divide-slate-200 text-xs">
                    <thead className="bg-slate-50">
                      <tr>
                        {preview.columns.map((col) => (
                          <th
                            key={col}
                            className="whitespace-nowrap px-3 py-2 text-left font-semibold text-slate-600"
                          >
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {preview.preview_rows.map((row, idx) => (
                        <tr key={idx}>
                          {preview.columns.map((col) => (
                            <td
                              key={col}
                              className="whitespace-nowrap px-3 py-2 text-slate-700"
                            >
                              {row[col] === null || row[col] === undefined ? (
                                <span className="italic text-rose-500">null</span>
                              ) : (
                                String(row[col])
                              )}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : null}
          </section>
        </div>
      )}
    </div>
  );
}

export default function DatasetsPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-slate-500">Loading datasets module...</div>}>
      <DatasetsContent />
    </Suspense>
  );
}
