"use client";

import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardCheck,
  Edit3,
  Loader2,
  Save,
  ShieldAlert,
  Sparkles,
  UserCheck,
} from "lucide-react";

import {
  fetchResearcherHypothesis,
  saveResearcherHypothesis,
} from "@/services/api";
import type {
  AgentExecutionRecord,
  DatasetRecord,
  ResearcherHypothesisResponse,
  ResearcherHypothesisUpsertPayload,
} from "@/types";

const SUPPORTED_METHODS = [
  {
    value: "OLS regression",
    label: "OLS regression",
    helper: "Fits a multivariable linear model with classical & HC3 robust standard errors and diagnostics.",
  },
  {
    value: "Pearson correlation",
    label: "Pearson correlation",
    helper: "Measures linear association between numeric variables (evaluates the primary predictor–outcome pair).",
  },
  {
    value: "Spearman correlation",
    label: "Spearman correlation",
    helper: "Measures rank/monotonic association between numeric variables (evaluates the primary predictor–outcome pair).",
  },
] as const;

type SupportedMethod = (typeof SUPPORTED_METHODS)[number]["value"];

const KNOWN_IDENTIFIER_NAMES = new Set([
  "id",
  "index",
  "idx",
  "row_id",
  "record_id",
  "patient_id",
  "student_id",
  "participant_id",
  "user_id",
  "sample_id",
  "subject_id",
  "patientid",
  "studentid",
  "participantid",
  "recordid",
]);

export function isIdentifierColumn(columnName: string): boolean {
  const norm = columnName.trim().toLowerCase();
  if (KNOWN_IDENTIFIER_NAMES.has(norm)) return true;
  return norm.endsWith("_id");
}

function isSupportedMethod(value: string): value is SupportedMethod {
  return SUPPORTED_METHODS.some((m) => m.value === value);
}

interface ResearcherHypothesisEditorProps {
  researchId: number;
  activeDataset: DatasetRecord | null;
  hypothesisAgent: AgentExecutionRecord | null;
  savedHypothesis: ResearcherHypothesisResponse | null;
  onSaved: (record: ResearcherHypothesisResponse) => void;
}

export function ResearcherHypothesisEditor({
  researchId,
  activeDataset,
  hypothesisAgent,
  savedHypothesis,
  onSaved,
}: ResearcherHypothesisEditorProps) {
  const [researchHypothesis, setResearchHypothesis] = useState("");
  const [nullHypothesis, setNullHypothesis] = useState("");
  const [alternativeHypothesis, setAlternativeHypothesis] = useState("");
  const [independentVars, setIndependentVars] = useState<string[]>([]);
  const [unmatchedIndependentVars, setUnmatchedIndependentVars] = useState<string[]>([]);
  const [manualIndepText, setManualIndepText] = useState("");
  const [dependentVar, setDependentVar] = useState("");
  const [unmatchedDependentVar, setUnmatchedDependentVar] = useState<string | null>(null);
  const [statisticalMethod, setStatisticalMethod] =
    useState<SupportedMethod>("OLS regression");
  const [rationale, setRationale] = useState("");

  const [step, setStep] = useState<"edit" | "review">("edit");
  const [confirmChecked, setConfirmChecked] = useState(false);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [validationErrors, setValidationErrors] = useState<string[]>([]);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [loadedRecord, setLoadedRecord] =
    useState<ResearcherHypothesisResponse | null>(savedHypothesis);
  const [isExpanded, setIsExpanded] = useState(false);

  // Column categorization from active dataset (excluding identifiers)
  const { analyticalColumns, excludedIdentifiers, numericColumns } = useMemo(() => {
    const allCols = activeDataset?.columns ?? [];
    const colTypes = activeDataset?.column_types ?? {};
    const excluded: string[] = [];
    const analytical: string[] = [];
    const numeric: string[] = [];

    for (const col of allCols) {
      if (isIdentifierColumn(col)) {
        excluded.push(col);
      } else {
        analytical.push(col);
        if (colTypes[col] === "numeric") {
          numeric.push(col);
        }
      }
    }
    return {
      analyticalColumns: analytical,
      excludedIdentifiers: excluded,
      numericColumns: numeric,
    };
  }, [activeDataset]);

  const hasDatasetColumns = analyticalColumns.length > 0;
  const selectableColumns = numericColumns.length > 0 ? numericColumns : analyticalColumns;

  const applyRecordToForm = (
    rec: ResearcherHypothesisResponse | null,
    availableCols: string[]
  ) => {
    const hasCols = availableCols.length > 0;
    if (rec) {
      setResearchHypothesis(rec.research_hypothesis);
      setNullHypothesis(rec.null_hypothesis);
      setAlternativeHypothesis(rec.alternative_hypothesis);
      if (hasCols) {
        const colSet = new Set(availableCols);
        const matchedIndep = rec.independent_variables.filter((col) =>
          colSet.has(col)
        );
        const unmatchedIndep = rec.independent_variables.filter(
          (col) => !colSet.has(col)
        );
        setIndependentVars(matchedIndep);
        setUnmatchedIndependentVars(unmatchedIndep);
        setManualIndepText(matchedIndep.join(", "));
        if (colSet.has(rec.dependent_variable)) {
          setDependentVar(rec.dependent_variable);
          setUnmatchedDependentVar(null);
        } else {
          setDependentVar("");
          setUnmatchedDependentVar(rec.dependent_variable || null);
        }
      } else {
        setIndependentVars(rec.independent_variables);
        setUnmatchedIndependentVars([]);
        setManualIndepText(rec.independent_variables.join(", "));
        setDependentVar(rec.dependent_variable);
        setUnmatchedDependentVar(null);
      }
      setStatisticalMethod(
        isSupportedMethod(rec.statistical_method)
          ? rec.statistical_method
          : "OLS regression"
      );
      setRationale(rec.rationale);
    } else {
      setResearchHypothesis("");
      setNullHypothesis("");
      setAlternativeHypothesis("");
      setIndependentVars([]);
      setUnmatchedIndependentVars([]);
      setManualIndepText("");
      setDependentVar("");
      setUnmatchedDependentVar(null);
      setStatisticalMethod("OLS regression");
      setRationale("");
    }
  };

  // Keep form synchronized when switching projects or fetching saved hypothesis
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setSuccessMsg(null);
    setValidationErrors([]);
    setStep("edit");
    setConfirmChecked(false);

    fetchResearcherHypothesis(researchId)
      .then((rec) => {
        if (!active) return;
        setLoadedRecord(rec);
        applyRecordToForm(rec, selectableColumns);
        setIsExpanded(!rec);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load saved hypothesis."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [researchId]); // eslint-disable-line react-hooks/exhaustive-deps

  // Reconcile previously saved variables when active dataset columns finish loading or change
  useEffect(() => {
    if (!hasDatasetColumns) return;
    const colSet = new Set(selectableColumns);
    const droppedIndep = independentVars.filter((col) => !colSet.has(col));
    if (droppedIndep.length > 0) {
      const matchedIndep = independentVars.filter((col) => colSet.has(col));
      setIndependentVars(matchedIndep);
      setManualIndepText(matchedIndep.join(", "));
      setUnmatchedIndependentVars((existing) =>
        Array.from(new Set([...existing, ...droppedIndep]))
      );
    }
    if (dependentVar && !colSet.has(dependentVar)) {
      setUnmatchedDependentVar(dependentVar);
      setDependentVar("");
    }
  }, [hasDatasetColumns, selectableColumns, independentVars, dependentVar]);

  const provenance = useMemo(() => {
    if (loadedRecord) {
      return loadedRecord.researcher_confirmed
        ? {
            kind: "researcher_confirmed" as const,
            label: "Researcher-authored · Confirmed",
            className: "bg-emerald-50 text-emerald-800 ring-emerald-200",
          }
        : {
            kind: "researcher_draft" as const,
            label: "Researcher-authored · Unconfirmed Draft",
            className: "bg-blue-50 text-blue-800 ring-blue-200",
          };
    }
    const agentOutput = hypothesisAgent?.output;
    if (agentOutput?.generated_by_ai === true) {
      return {
        kind: "ai_generated" as const,
        label: "AI-generated (Unvalidated Draft)",
        className: "bg-purple-50 text-purple-800 ring-purple-200",
      };
    }
    return {
      kind: "not_supplied" as const,
      label: "Not yet supplied",
      className: "bg-amber-50 text-amber-800 ring-amber-200",
    };
  }, [loadedRecord, hypothesisAgent]);

  const effectiveIndependentVars = useMemo(() => {
    if (hasDatasetColumns) {
      return independentVars;
    }
    const seen = new Set<string>();
    const parsed: string[] = [];
    for (const raw of manualIndepText.split(",")) {
      const trimmed = raw.trim();
      if (!trimmed) continue;
      const key = trimmed.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      parsed.push(trimmed);
    }
    return parsed;
  }, [hasDatasetColumns, independentVars, manualIndepText]);

  const toggleIndependentVar = (col: string) => {
    const next = independentVars.includes(col)
      ? independentVars.filter((item) => item !== col)
      : [...independentVars, col];
    setIndependentVars(next);
    setManualIndepText(next.join(", "));
  };

  const handleDependentChange = (nextDep: string) => {
    setDependentVar(nextDep);
    if (nextDep) {
      setUnmatchedDependentVar(null);
      const next = independentVars.filter(
        (col) => col.toLowerCase() !== nextDep.toLowerCase()
      );
      setIndependentVars(next);
      setManualIndepText(next.join(", "));
    }
  };

  const validateForm = (): string[] => {
    const errs: string[] = [];
    const rh = researchHypothesis.trim();
    const h0 = nullHypothesis.trim();
    const h1 = alternativeHypothesis.trim();
    const dep = dependentVar.trim();
    const rat = rationale.trim();
    const indep = effectiveIndependentVars;

    if (rh.length < 5) {
      errs.push("Research hypothesis must be at least 5 characters.");
    }
    if (h0.length < 5) {
      errs.push("Null hypothesis (H0) must be at least 5 characters.");
    }
    if (h1.length < 5) {
      errs.push("Alternative hypothesis (H1) must be at least 5 characters.");
    }
    if (indep.length === 0) {
      errs.push("Select or enter at least one independent variable.");
    }
    if (!dep) {
      errs.push("Select or enter a dependent variable.");
    }
    if (dep && isIdentifierColumn(dep)) {
      errs.push(
        `Dependent variable '${dep}' is a record identifier and cannot be used in modeling.`
      );
    }
    for (const col of indep) {
      if (isIdentifierColumn(col)) {
        errs.push(
          `Independent variable '${col}' is a record identifier and cannot be used in modeling.`
        );
      }
    }
    if (dep && indep.some((col) => col.toLowerCase() === dep.toLowerCase())) {
      errs.push(
        "Dependent variable must not also be selected as an independent variable."
      );
    }
    if (hasDatasetColumns) {
      const colSet = new Set(selectableColumns);
      if (dep && !colSet.has(dep)) {
        errs.push(
          `Dependent variable '${dep}' is not a valid numeric analytical column in the active dataset.`
        );
      }
      for (const col of indep) {
        if (!colSet.has(col)) {
          errs.push(
            `Independent variable '${col}' is not a valid numeric analytical column in the active dataset.`
          );
        }
      }
    }
    if (!isSupportedMethod(statisticalMethod)) {
      errs.push(
        "Select a supported statistical method (OLS regression, Pearson correlation, or Spearman correlation)."
      );
    }
    if (rat.length < 10) {
      errs.push("Rationale must be at least 10 characters.");
    }
    return errs;
  };

  const handleReviewClick = () => {
    setSuccessMsg(null);
    setError(null);
    const errs = validateForm();
    setValidationErrors(errs);
    if (errs.length === 0) {
      setConfirmChecked(false);
      setStep("review");
    }
  };

  const handlePersist = async (confirmed: boolean) => {
    if (confirmed && !confirmChecked) return;
    const errs = validateForm();
    setValidationErrors(errs);
    if (errs.length > 0) {
      setStep("edit");
      return;
    }

    setSaving(true);
    setError(null);
    setSuccessMsg(null);

    const payload: ResearcherHypothesisUpsertPayload = {
      research_hypothesis: researchHypothesis.trim(),
      null_hypothesis: nullHypothesis.trim(),
      alternative_hypothesis: alternativeHypothesis.trim(),
      independent_variables: effectiveIndependentVars,
      dependent_variable: dependentVar.trim(),
      statistical_method: statisticalMethod,
      rationale: rationale.trim(),
      researcher_confirmed: confirmed,
    };

    try {
      const saved = await saveResearcherHypothesis(researchId, payload);
      setLoadedRecord(saved);
      applyRecordToForm(saved, selectableColumns);
      setStep("edit");
      setConfirmChecked(false);
      setIsExpanded(false);
      setSuccessMsg(
        confirmed
          ? "Saved and confirmed as researcher-authored (not AI-generated). Future workflow runs will use these hypotheses."
          : "Saved as an unconfirmed draft (not AI-generated). It will NOT be used by the workflow until explicitly confirmed."
      );
      onSaved(saved);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to save researcher-authored hypothesis."
      );
    } finally {
      setSaving(false);
    }
  };

  const selectedMethodMeta = SUPPORTED_METHODS.find(
    (m) => m.value === statisticalMethod
  );

  return (
    <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <UserCheck className="h-4 w-4 text-blue-600" />
            Researcher-Authored Hypothesis
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Define, review, and explicitly confirm testable H0/H1 hypotheses without relying on an LLM.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${provenance.className}`}
          >
            {provenance.kind === "ai_generated" ? (
              <Sparkles className="h-3 w-3" />
            ) : provenance.kind === "not_supplied" ? (
              <ShieldAlert className="h-3 w-3" />
            ) : (
              <UserCheck className="h-3 w-3" />
            )}
            {provenance.label}
          </span>
          {loadedRecord && !isExpanded ? (
            <button
              type="button"
              onClick={() => {
                setIsExpanded(true);
                setStep("edit");
                setSuccessMsg(null);
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Edit3 className="h-3.5 w-3.5" />
              Edit Hypothesis
            </button>
          ) : null}
        </div>
      </div>

      {loading ? (
        <div className="mt-4 flex items-center gap-2 text-xs text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading saved hypothesis...
        </div>
      ) : null}

      {error ? (
        <div
          role="alert"
          className="mt-4 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      ) : null}

      {successMsg ? (
        <div
          role="status"
          className="mt-4 flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
          <span>{successMsg}</span>
        </div>
      ) : null}

      {!loading && loadedRecord && !isExpanded ? (
        <div className="mt-4 space-y-2.5 rounded-xl border border-slate-100 bg-slate-50/70 p-4 text-xs text-slate-700">
          <p>
            <strong className="text-slate-900">Provenance:</strong>{" "}
            Researcher-authored (not AI-generated) ·{" "}
            <strong className="text-slate-900">Status:</strong>{" "}
            {loadedRecord.researcher_confirmed
              ? "Confirmed for workflow execution"
              : "Saved draft (unconfirmed — workflow will skip until confirmed)"}
          </p>
          <p>
            <strong className="text-slate-900">Research Hypothesis:</strong>{" "}
            {loadedRecord.research_hypothesis}
          </p>
          <p>
            <strong className="text-slate-900">H0:</strong>{" "}
            {loadedRecord.null_hypothesis}
          </p>
          <p>
            <strong className="text-slate-900">H1:</strong>{" "}
            {loadedRecord.alternative_hypothesis}
          </p>
          <p>
            <strong className="text-slate-900">Independent Variables:</strong>{" "}
            {loadedRecord.independent_variables.join(", ")} ·{" "}
            <strong className="text-slate-900">Dependent Variable:</strong>{" "}
            {loadedRecord.dependent_variable} ·{" "}
            <strong className="text-slate-900">Method:</strong>{" "}
            {loadedRecord.statistical_method}
          </p>
          <p>
            <strong className="text-slate-900">Rationale:</strong>{" "}
            {loadedRecord.rationale}
          </p>
          {loadedRecord.confirmed_at ? (
            <p className="text-[11px] text-slate-500">
              Confirmed at: {new Date(loadedRecord.confirmed_at).toLocaleString()}
            </p>
          ) : null}
        </div>
      ) : null}

      {!loading && isExpanded && step === "edit" ? (
        <div className="mt-4 space-y-4">
          {validationErrors.length > 0 ? (
            <div
              role="alert"
              className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800"
            >
              <p className="font-semibold">Please fix the following before reviewing:</p>
              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                {validationErrors.map((msg, idx) => (
                  <li key={`val-${idx}-${msg}`}>{msg}</li>
                ))}
              </ul>
            </div>
          ) : null}

          <div className="grid gap-4 md:grid-cols-1">
            <div>
              <label
                htmlFor="rh-research-hypothesis"
                className="mb-1 block text-xs font-semibold text-slate-700"
              >
                Research Hypothesis
              </label>
              <textarea
                id="rh-research-hypothesis"
                rows={2}
                value={researchHypothesis}
                onChange={(e) => setResearchHypothesis(e.target.value)}
                placeholder="State the testable research hypothesis grounded in your dataset variables..."
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label
                  htmlFor="rh-h0"
                  className="mb-1 block text-xs font-semibold text-slate-700"
                >
                  Null Hypothesis (H0)
                </label>
                <textarea
                  id="rh-h0"
                  rows={2}
                  value={nullHypothesis}
                  onChange={(e) => setNullHypothesis(e.target.value)}
                  placeholder="H0: No linear association / no effect..."
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
              </div>
              <div>
                <label
                  htmlFor="rh-h1"
                  className="mb-1 block text-xs font-semibold text-slate-700"
                >
                  Alternative Hypothesis (H1)
                </label>
                <textarea
                  id="rh-h1"
                  rows={2}
                  value={alternativeHypothesis}
                  onChange={(e) => setAlternativeHypothesis(e.target.value)}
                  placeholder="H1: At least one predictor has a non-zero association..."
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-semibold text-slate-800">
                Variable Selection
                {activeDataset ? (
                  <span className="ml-1.5 font-normal text-slate-500">
                    (from {activeDataset.original_filename})
                  </span>
                ) : null}
              </p>
              {excludedIdentifiers.length > 0 ? (
                <span className="text-[11px] text-slate-500">
                  Excluded identifier column(s):{" "}
                  <code className="rounded bg-slate-200/70 px-1 py-0.5 font-mono text-slate-700">
                    {excludedIdentifiers.join(", ")}
                  </code>
                </span>
              ) : null}
            </div>

            {hasDatasetColumns &&
            (unmatchedIndependentVars.length > 0 || unmatchedDependentVar) ? (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-[11px] text-amber-900">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-semibold">
                    Previous saved variable name(s) do not match the active dataset columns:
                  </p>
                  <button
                    type="button"
                    onClick={() => {
                      setUnmatchedIndependentVars([]);
                      setUnmatchedDependentVar(null);
                    }}
                    className="rounded border border-amber-300 bg-white px-2 py-0.5 font-medium text-amber-800 hover:bg-amber-100"
                  >
                    Dismiss notice
                  </button>
                </div>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">
                  {unmatchedIndependentVars.map((col) => (
                    <li key={`unmatched-indep-${col}`}>
                      Independent: <code className="rounded bg-amber-100 px-1 font-mono">{col}</code>
                    </li>
                  ))}
                  {unmatchedDependentVar ? (
                    <li>
                      Dependent:{" "}
                      <code className="rounded bg-amber-100 px-1 font-mono">
                        {unmatchedDependentVar}
                      </code>
                    </li>
                  ) : null}
                </ul>
                <p className="mt-1 text-amber-800">
                  These unmatched entries are excluded from validation and will be replaced by the exact CSV columns you select below when you save.
                </p>
              </div>
            ) : null}

            {hasDatasetColumns ? (
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <span className="mb-1.5 block text-xs font-medium text-slate-700">
                    Independent Variable(s) (predictors)
                  </span>
                  <div className="flex flex-wrap gap-2">
                    {selectableColumns.map((col) => {
                      const isDep =
                        dependentVar.toLowerCase() === col.toLowerCase();
                      const checked = independentVars.includes(col);
                      return (
                        <label
                          key={`indep-${col}`}
                          className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                            isDep
                              ? "cursor-not-allowed border-slate-200 bg-slate-100 text-slate-400"
                              : checked
                              ? "border-blue-500 bg-blue-50 text-blue-800"
                              : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                          }`}
                        >
                          <input
                            type="checkbox"
                            className="h-3.5 w-3.5 accent-blue-600"
                            disabled={isDep}
                            checked={checked}
                            onChange={() => toggleIndependentVar(col)}
                          />
                          <span className="font-mono">{col}</span>
                        </label>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="rh-dep-var"
                    className="mb-1.5 block text-xs font-medium text-slate-700"
                  >
                    Dependent Variable (outcome)
                  </label>
                  <select
                    id="rh-dep-var"
                    value={dependentVar}
                    onChange={(e) => handleDependentChange(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-mono text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
                  >
                    <option value="">Select outcome column...</option>
                    {selectableColumns.map((col) => (
                      <option key={`dep-${col}`} value={col}>
                        {col}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <label
                    htmlFor="rh-indep-manual"
                    className="mb-1 block text-xs font-medium text-slate-700"
                  >
                    Independent Variable(s) (comma-separated)
                  </label>
                  <input
                    id="rh-indep-manual"
                    type="text"
                    value={manualIndepText}
                    onChange={(e) => setManualIndepText(e.target.value)}
                    placeholder="e.g., age, blood_pressure, cholesterol"
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-mono text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
                  />
                  <p className="mt-1 text-[11px] text-slate-500">
                    Upload a CSV on Datasets to enable automatic column selection.
                  </p>
                </div>
                <div>
                  <label
                    htmlFor="rh-dep-manual"
                    className="mb-1 block text-xs font-medium text-slate-700"
                  >
                    Dependent Variable (outcome)
                  </label>
                  <input
                    id="rh-dep-manual"
                    type="text"
                    value={dependentVar}
                    onChange={(e) => setDependentVar(e.target.value)}
                    placeholder="e.g., disease_risk"
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-mono text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
                  />
                </div>
              </div>
            )}
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label
                htmlFor="rh-method"
                className="mb-1 block text-xs font-semibold text-slate-700"
              >
                Statistical Method (supported only)
              </label>
              <select
                id="rh-method"
                value={statisticalMethod}
                onChange={(e) =>
                  setStatisticalMethod(e.target.value as SupportedMethod)
                }
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                {SUPPORTED_METHODS.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
              {selectedMethodMeta ? (
                <p className="mt-1 text-[11px] text-slate-500">
                  {selectedMethodMeta.helper}
                </p>
              ) : null}
              {statisticalMethod !== "OLS regression" &&
              effectiveIndependentVars.length > 1 ? (
                <p className="mt-1 text-[11px] text-amber-700">
                  Note: For {statisticalMethod}, the Experiment Agent evaluates the primary pair ({effectiveIndependentVars[0]} vs {dependentVar || "outcome"}).
                </p>
              ) : null}
            </div>

            <div>
              <label
                htmlFor="rh-rationale"
                className="mb-1 block text-xs font-semibold text-slate-700"
              >
                Rationale
              </label>
              <textarea
                id="rh-rationale"
                rows={3}
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                placeholder="Explain why these variables, H0/H1, and statistical method fit your research question and dataset limitations..."
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
            <p className="text-[11px] text-slate-500">
              Provenance will be recorded as{" "}
              <strong className="text-slate-700">researcher-authored (not AI-generated)</strong>.
              Nothing is saved or confirmed automatically.
            </p>
            <div className="flex flex-wrap gap-2">
              {loadedRecord ? (
                <button
                  type="button"
                  onClick={() => {
                    applyRecordToForm(loadedRecord, selectableColumns);
                    setIsExpanded(false);
                    setValidationErrors([]);
                    setStep("edit");
                  }}
                  className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
              ) : null}
              <button
                type="button"
                onClick={handleReviewClick}
                className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
              >
                <ClipboardCheck className="h-3.5 w-3.5" />
                Review Before Saving
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {!loading && isExpanded && step === "review" ? (
        <div className="mt-4 space-y-4 rounded-xl border border-blue-200 bg-blue-50/40 p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-900">
              Review Researcher-Authored Hypothesis
            </h3>
            <span className="rounded-full bg-blue-100 px-2.5 py-0.5 text-[11px] font-semibold text-blue-800">
              Provenance: Researcher-authored (not AI-generated)
            </span>
          </div>

          <dl className="space-y-2 text-slate-700">
            <div>
              <dt className="font-semibold text-slate-900">Research Hypothesis</dt>
              <dd>{researchHypothesis.trim()}</dd>
            </div>
            <div>
              <dt className="font-semibold text-slate-900">Null Hypothesis (H0)</dt>
              <dd>{nullHypothesis.trim()}</dd>
            </div>
            <div>
              <dt className="font-semibold text-slate-900">Alternative Hypothesis (H1)</dt>
              <dd>{alternativeHypothesis.trim()}</dd>
            </div>
            <div className="grid gap-2 sm:grid-cols-3">
              <div>
                <dt className="font-semibold text-slate-900">Independent Variables</dt>
                <dd className="font-mono">{effectiveIndependentVars.join(", ")}</dd>
              </div>
              <div>
                <dt className="font-semibold text-slate-900">Dependent Variable</dt>
                <dd className="font-mono">{dependentVar.trim()}</dd>
              </div>
              <div>
                <dt className="font-semibold text-slate-900">Statistical Method</dt>
                <dd>{statisticalMethod}</dd>
              </div>
            </div>
            <div>
              <dt className="font-semibold text-slate-900">Rationale</dt>
              <dd>{rationale.trim()}</dd>
            </div>
          </dl>

          <label className="flex items-start gap-2.5 rounded-lg border border-slate-200 bg-white p-3 text-slate-800">
            <input
              type="checkbox"
              className="mt-0.5 h-4 w-4 accent-emerald-600"
              checked={confirmChecked}
              onChange={(e) => setConfirmChecked(e.target.checked)}
            />
            <span>
              I confirm that I authored and reviewed these hypotheses (H0 and H1),
              selected appropriate non-identifier variables, and want to mark them{" "}
              <strong>confirmed</strong> as{" "}
              <strong>researcher-authored (not AI-generated)</strong> for future
              workflow runs.
            </span>
          </label>

          <div className="flex flex-wrap items-center justify-end gap-2">
            <button
              type="button"
              disabled={saving}
              onClick={() => setStep("edit")}
              className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              Back to Edit
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => void handlePersist(false)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-blue-200 bg-white px-3.5 py-2 text-xs font-semibold text-blue-700 hover:bg-blue-50 disabled:opacity-60"
            >
              <Save className="h-3.5 w-3.5" />
              Save Draft (Unconfirmed)
            </button>
            <button
              type="button"
              disabled={saving || !confirmChecked}
              onClick={() => void handlePersist(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {saving ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Saving...
                </>
              ) : (
                <>
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Confirm &amp; Save Hypothesis
                </>
              )}
            </button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
