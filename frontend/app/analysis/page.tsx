"use client";

import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  FlaskConical,
  Lightbulb,
  Loader2,
  Play,
  ShieldCheck,
} from "lucide-react";

import { EmptyState } from "@/components/common/EmptyState";
import { ProjectSelector } from "@/components/common/ProjectSelector";
import { StatusBadge } from "@/components/common/StatusBadge";
import { ResearcherHypothesisEditor } from "@/components/hypothesis/ResearcherHypothesisEditor";
import {
  fetchResearchAgents,
  fetchResearchDatasets,
  fetchResearchProjects,
  fetchResearchVisualizations,
  fetchResearcherHypothesis,
  runCorrelationStats,
  runDescriptiveStats,
  runFullExperiment,
  runOLSRegression,
} from "@/services/api";
import type {
  AgentExecutionRecord,
  CorrelationStatsResult,
  DatasetRecord,
  DescriptiveStatsResult,
  OLSRegressionResult,
  ResearchProject,
  ResearcherHypothesisResponse,
  VisualizationRecord,
} from "@/types";

const PlotlyChart = dynamic(
  () => import("@/components/charts/PlotlyChart").then((mod) => mod.PlotlyChart),
  { ssr: false, loading: () => <div className="h-[340px] animate-pulse rounded-xl bg-slate-100" /> }
);

function AnalysisContent() {
  const searchParams = useSearchParams();
  const initialId = Number(searchParams.get("projectId")) || null;

  const [projects, setProjects] = useState<ResearchProject[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(initialId);
  const [datasets, setDatasets] = useState<DatasetRecord[]>([]);
  const [activeDatasetId, setActiveDatasetId] = useState<number | null>(null);
  const [visualizations, setVisualizations] = useState<VisualizationRecord[]>([]);
  const [agents, setAgents] = useState<AgentExecutionRecord[]>([]);
  const [savedHypothesis, setSavedHypothesis] =
    useState<ResearcherHypothesisResponse | null>(null);

  const [descStats, setDescStats] = useState<DescriptiveStatsResult | null>(null);
  const [corrMethod, setCorrMethod] = useState<"pearson" | "spearman">("pearson");
  const [corrStats, setCorrStats] = useState<CorrelationStatsResult | null>(null);
  const [depVar, setDepVar] = useState("");
  const [indepVar, setIndepVar] = useState("");
  const [olsStats, setOlsStats] = useState<OLSRegressionResult | null>(null);

  const [loadingProjects, setLoadingProjects] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchResearchProjects()
      .then((list) => {
        setProjects(list);
        if (!initialId && list.length > 0) setSelectedId(list[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load projects."))
      .finally(() => setLoadingProjects(false));
  }, [initialId]);

  const loadProjectData = useCallback(async (projectId: number) => {
    try {
      const [ds, viz, ag, hyp] = await Promise.all([
        fetchResearchDatasets(projectId),
        fetchResearchVisualizations(projectId),
        fetchResearchAgents(projectId),
        fetchResearcherHypothesis(projectId).catch(() => null),
      ]);
      setDatasets(ds);
      setVisualizations(viz);
      setAgents(ag);
      setSavedHypothesis(hyp);
      if (ds.length > 0) {
        const chosen = ds[0];
        setActiveDatasetId(chosen.id);
        const numericCols = Object.entries(chosen.column_types ?? {})
          .filter(([, kind]) => kind === "numeric")
          .map(([col]) => col);
        if (numericCols.length >= 2) {
          setIndepVar((prev) => prev || numericCols[0]);
          setDepVar((prev) => prev || numericCols[numericCols.length - 1]);
        }
      } else {
        setActiveDatasetId(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analysis data.");
    }
  }, []);

  useEffect(() => {
    if (selectedId) {
      setDescStats(null);
      setCorrStats(null);
      setOlsStats(null);
      void loadProjectData(selectedId);
    }
  }, [selectedId, loadProjectData]);

  const activeDataset = datasets.find((d) => d.id === activeDatasetId) ?? null;
  const numericCols = Object.entries(activeDataset?.column_types ?? {})
    .filter(([, kind]) => kind === "numeric")
    .map(([col]) => col);

  const handleRunFull = async () => {
    if (!selectedId) return;
    setBusy("pipeline");
    setError(null);
    try {
      await runFullExperiment(selectedId, {
        dataset_id: activeDatasetId ?? undefined,
      });
      await loadProjectData(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Experiment pipeline failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleDescriptive = async () => {
    if (!activeDatasetId || !selectedId) return;
    setBusy("desc");
    setError(null);
    try {
      const res = await runDescriptiveStats(activeDatasetId);
      setDescStats(res);
      await loadProjectData(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Descriptive statistics failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleCorrelation = async () => {
    if (!activeDatasetId || !selectedId) return;
    setBusy("corr");
    setError(null);
    try {
      const res = await runCorrelationStats(activeDatasetId, { method: corrMethod });
      setCorrStats(res);
      await loadProjectData(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Correlation analysis failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleOLS = async () => {
    if (!activeDatasetId || !selectedId || !depVar || !indepVar) return;
    setBusy("ols");
    setError(null);
    try {
      const res = await runOLSRegression(activeDatasetId, {
        dependent_variable: depVar,
        independent_variables: [indepVar],
      });
      setOlsStats(res);
      await loadProjectData(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "OLS regression failed.");
    } finally {
      setBusy(null);
    }
  };

  const hypothesisAgent = [...agents].reverse().find((a) => a.agent_name === "hypothesis_agent");
  const experimentAgent = [...agents].reverse().find((a) => a.agent_name === "experiment_agent");
  const criticAgent = [...agents].reverse().find((a) => a.agent_name === "critic_agent");
  const hypEval = (experimentAgent?.output?.hypothesis_evaluation ?? null) as Record<string, unknown> | null;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Experiments &amp; Statistical Analysis
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Real Python calculations (Pandas, NumPy, SciPy, Statsmodels) and interactive Plotly.js charts rendered directly from backend results.
          </p>
        </div>
        {selectedId ? (
          <button
            type="button"
            onClick={() => void handleRunFull()}
            disabled={busy !== null}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:opacity-95 disabled:opacity-60"
          >
            {busy === "pipeline" ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Running Pipeline...
              </>
            ) : (
              <>
                <Play className="h-4 w-4" />
                Run Full Experiment Pipeline
              </>
            )}
          </button>
        ) : null}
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

      {selectedId ? (
        <ResearcherHypothesisEditor
          researchId={selectedId}
          activeDataset={activeDataset}
          hypothesisAgent={hypothesisAgent ?? null}
          savedHypothesis={savedHypothesis}
          onSaved={(rec) => setSavedHypothesis(rec)}
        />
      ) : null}

      {datasets.length === 0 ? (
        <EmptyState
          icon={<FlaskConical className="h-6 w-6" />}
          title="No dataset available for statistical analysis"
          description="Upload a CSV dataset on the Datasets page to run descriptive statistics, correlation, OLS regression, and generate Plotly charts."
        />
      ) : (
        <section className="grid gap-4 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs lg:grid-cols-3">
          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">1. Descriptive Stats</h2>
            <p className="text-xs text-slate-500">
              Dataset: <strong>{activeDataset?.original_filename}</strong>
            </p>
            <button
              type="button"
              onClick={() => void handleDescriptive()}
              disabled={busy !== null}
              className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {busy === "desc" ? "Computing..." : "Compute Descriptive Stats"}
            </button>
          </div>

          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">2. Correlation Analysis</h2>
            <select
              value={corrMethod}
              onChange={(e) => setCorrMethod(e.target.value as "pearson" | "spearman")}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
            >
              <option value="pearson">Pearson correlation</option>
              <option value="spearman">Spearman rank correlation</option>
            </select>
            <button
              type="button"
              onClick={() => void handleCorrelation()}
              disabled={busy !== null}
              className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {busy === "corr" ? "Computing..." : "Run Correlation Matrix"}
            </button>
          </div>

          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">3. OLS Regression</h2>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={indepVar}
                onChange={(e) => setIndepVar(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
              >
                <option value="">Predictor (X)</option>
                {numericCols.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
              <select
                value={depVar}
                onChange={(e) => setDepVar(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
              >
                <option value="">Outcome (Y)</option>
                {numericCols.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <button
              type="button"
              onClick={() => void handleOLS()}
              disabled={busy !== null || !depVar || !indepVar}
              className="rounded-lg bg-purple-600 px-4 py-2 text-xs font-semibold text-white hover:bg-purple-700 disabled:opacity-60"
            >
              {busy === "ols" ? "Fitting OLS..." : "Fit OLS Regression"}
            </button>
          </div>
        </section>
      )}

      {descStats ? (
        <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">Descriptive Statistics</h2>
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50">
                <tr>
                  {["Column", "Count", "Mean", "Median", "Mode", "Min", "Max", "SD", "Variance", "Q1", "Q3", "IQR"].map((h) => (
                    <th key={h} className="px-3 py-2 text-left font-semibold text-slate-600">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {Object.entries(descStats.summary).map(([col, s]) => (
                  <tr key={col}>
                    <td className="px-3 py-2 font-semibold text-slate-900">{col}</td>
                    <td className="px-3 py-2">{s.count}</td>
                    <td className="px-3 py-2">{s.mean ?? "—"}</td>
                    <td className="px-3 py-2">{s.median ?? "—"}</td>
                    <td className="px-3 py-2">{s.mode ?? "—"}</td>
                    <td className="px-3 py-2">{s.min ?? "—"}</td>
                    <td className="px-3 py-2">{s.max ?? "—"}</td>
                    <td className="px-3 py-2">{s.std_dev ?? "—"}</td>
                    <td className="px-3 py-2">{s.variance ?? "—"}</td>
                    <td className="px-3 py-2">{s.q1 ?? "—"}</td>
                    <td className="px-3 py-2">{s.q3 ?? "—"}</td>
                    <td className="px-3 py-2">{s.iqr ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {corrStats ? (
        <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <h2 className="text-base font-semibold capitalize text-slate-900">
            {corrStats.method} Correlation Results
          </h2>
          <p className="mt-1 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
            {corrStats.causation_disclaimer}
          </p>
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold">Pair</th>
                  <th className="px-3 py-2 text-left font-semibold">n</th>
                  <th className="px-3 py-2 text-left font-semibold">Coefficient</th>
                  <th className="px-3 py-2 text-left font-semibold">p-value</th>
                  <th className="px-3 py-2 text-left font-semibold">Strength</th>
                  <th className="px-3 py-2 text-left font-semibold">Interpretation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {corrStats.pairwise_results.map((row) => (
                  <tr key={`${row.variable_x}-${row.variable_y}`}>
                    <td className="px-3 py-2 font-medium">{row.variable_x} ↔ {row.variable_y}</td>
                    <td className="px-3 py-2">{row.n}</td>
                    <td className="px-3 py-2">{row.coefficient ?? "—"}</td>
                    <td className="px-3 py-2">{row.p_value ?? "—"}</td>
                    <td className="px-3 py-2 capitalize">{row.strength}</td>
                    <td className="px-3 py-2 text-slate-600">{row.interpretation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {olsStats ? (
        <section className="space-y-3 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-slate-900">
              OLS Regression: {olsStats.dependent_variable} ~ {olsStats.independent_variables.join(" + ")}
            </h2>
            <span className="font-mono text-xs text-slate-600">
              n={olsStats.sample_size} · R²={olsStats.r_squared ?? "—"} · Adj R²={olsStats.adjusted_r_squared ?? "—"} · F p={olsStats.f_pvalue ?? "—"}
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold">Term</th>
                  <th className="px-3 py-2 text-left font-semibold">Coefficient</th>
                  <th className="px-3 py-2 text-left font-semibold">Std. Error</th>
                  <th className="px-3 py-2 text-left font-semibold">p-value</th>
                  <th className="px-3 py-2 text-left font-semibold">95% CI</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {Object.keys(olsStats.coefficients).map((term) => {
                  const ci = olsStats.confidence_intervals[term];
                  return (
                    <tr key={term}>
                      <td className="px-3 py-2 font-mono font-medium">{term}</td>
                      <td className="px-3 py-2">{olsStats.coefficients[term] ?? "—"}</td>
                      <td className="px-3 py-2">{olsStats.std_errors[term] ?? "—"}</td>
                      <td className="px-3 py-2">{olsStats.p_values[term] ?? "—"}</td>
                      <td className="px-3 py-2 font-mono">
                        [{ci?.[0] ?? "—"}, {ci?.[1] ?? "—"}]
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {olsStats.model_warnings.length > 0 ? (
            <ul className="list-disc space-y-1 rounded-xl bg-amber-50 p-3 pl-7 text-xs text-amber-900">
              {olsStats.model_warnings.map((w, idx) => (
                <li key={`${idx}-${w}`}>{w}</li>
              ))}
            </ul>
          ) : null}

          {olsStats.robust_hc3 ? (
            <div className="space-y-2 rounded-xl border border-purple-200 bg-purple-50/50 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-semibold text-purple-900">
                  HC3 Heteroscedasticity-Consistent Robust Standard Errors
                </h3>
                <span className="font-mono text-[11px] text-purple-700">
                  Robust F={olsStats.robust_hc3.f_statistic ?? "—"} · p={olsStats.robust_hc3.f_pvalue ?? "—"}
                </span>
              </div>
              <p className="text-[11px] text-purple-800">{olsStats.robust_hc3.applied_reason}</p>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-purple-200 text-xs">
                  <thead>
                    <tr>
                      <th className="px-2 py-1.5 text-left font-semibold text-purple-900">Term</th>
                      <th className="px-2 py-1.5 text-left font-semibold text-purple-900">HC3 SE</th>
                      <th className="px-2 py-1.5 text-left font-semibold text-purple-900">HC3 t</th>
                      <th className="px-2 py-1.5 text-left font-semibold text-purple-900">HC3 p-value</th>
                      <th className="px-2 py-1.5 text-left font-semibold text-purple-900">HC3 95% CI</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-purple-100">
                    {Object.keys(olsStats.robust_hc3.std_errors).map((term) => {
                      const ci = olsStats.robust_hc3?.confidence_intervals[term];
                      return (
                        <tr key={`hc3-${term}`}>
                          <td className="px-2 py-1.5 font-mono font-medium">{term}</td>
                          <td className="px-2 py-1.5">{olsStats.robust_hc3?.std_errors[term] ?? "—"}</td>
                          <td className="px-2 py-1.5">{olsStats.robust_hc3?.t_values[term] ?? "—"}</td>
                          <td className="px-2 py-1.5">{olsStats.robust_hc3?.p_values[term] ?? "—"}</td>
                          <td className="px-2 py-1.5 font-mono">
                            [{ci?.[0] ?? "—"}, {ci?.[1] ?? "—"}]
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
            <strong className="text-slate-800">Interpretation Guide:</strong>{" "}
            {olsStats.validity_disclaimer}
            {typeof olsStats.residual_diagnostics?.condition_number === "number" ? (
              <span className="ml-1">
                (Condition number: <span className="font-mono">{olsStats.residual_diagnostics.condition_number}</span>
                {olsStats.residual_diagnostics.condition_number > 1000
                  ? " — elevated; check variable scaling and multicollinearity."
                  : "."}
                )
              </span>
            ) : null}
          </div>
        </section>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Lightbulb className="h-4 w-4 text-purple-600" />
              Hypothesis Evaluation
            </h2>
            {hypothesisAgent?.output?.generation_status === "researcher_authored" &&
            hypothesisAgent?.output?.generated_by_ai === false ? (
              <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800 ring-1 ring-inset ring-emerald-200">
                Researcher-Authored (Not AI-Generated)
              </span>
            ) : hypothesisAgent?.output?.generated_by_ai === true ? (
              <span className="rounded-full bg-purple-50 px-2.5 py-0.5 text-[11px] font-semibold text-purple-800 ring-1 ring-inset ring-purple-200">
                AI-Generated Draft
              </span>
            ) : savedHypothesis ? (
              <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-800 ring-1 ring-inset ring-blue-200">
                {savedHypothesis.researcher_confirmed
                  ? "Researcher-Authored · Ready for Next Run"
                  : "Researcher-Authored · Unconfirmed Draft"}
              </span>
            ) : (
              <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 ring-1 ring-inset ring-amber-200">
                Not Yet Supplied
              </span>
            )}
          </div>
          {!hypothesisAgent && !hypEval ? (
            <p className="mt-3 text-xs text-slate-500">
              Run the workflow or experiment pipeline to populate hypothesis evaluation from the backend.
            </p>
          ) : (
            <div className="mt-3 space-y-2 text-xs text-slate-700">
              {hypothesisAgent?.output?.generation_status === "researcher_authored" &&
              hypothesisAgent?.output?.generated_by_ai === false ? (
                <p className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-emerald-900">
                  <strong>Provenance:</strong> This evaluation used confirmed <strong>researcher-authored</strong> H0 and H1 hypotheses (<strong>not</strong> AI-generated).
                </p>
              ) : hypothesisAgent?.status === "skipped" ||
                hypothesisAgent?.output?.generation_status === "pending_llm_configuration" ? (
                <p className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-amber-900">
                  <strong>Offline Mode Notice:</strong> No LLM provider is configured, so the Hypothesis Agent was skipped in the last workflow run.{" "}
                  <strong>H0 and H1 require researcher input</strong> (use the editor above) and were <strong>not</strong> generated by an AI agent.
                </p>
              ) : null}
              <p><strong>H0:</strong> {String(hypothesisAgent?.output?.null_hypothesis ?? hypEval?.null_hypothesis ?? "Researcher input required")}</p>
              <p><strong>H1:</strong> {String(hypothesisAgent?.output?.alternative_hypothesis ?? hypEval?.alternative_hypothesis ?? "Researcher input required")}</p>
              {hypEval && Object.keys(hypEval).length > 0 ? (
                <div className="mt-2 rounded-xl bg-blue-50/60 p-3 text-blue-900">
                  <p>
                    <strong>Method:</strong> {String(hypEval.method_used ?? "—")} ·{" "}
                    <strong>alpha:</strong> {String(hypEval.significance_level ?? "0.05")} ·{" "}
                    <strong>p-value:</strong> {String(hypEval.p_value ?? "—")} ·{" "}
                    <strong>Decision:</strong> {String(hypEval.decision ?? "inconclusive")}
                  </p>
                  <p className="mt-1">{String(hypEval.interpretation ?? "")}</p>
                  <p className="mt-1.5 text-[11px] text-blue-800">
                    Statistical significance (p &lt; α) does not prove practical significance (effect size / R²) or causation.
                  </p>
                </div>
              ) : null}
            </div>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <ShieldCheck className="h-4 w-4 text-blue-600" />
              Critic Agent Feedback
            </h2>
            {criticAgent?.output?.quality_status ? (
              <StatusBadge status={String(criticAgent.output.quality_status)} />
            ) : null}
          </div>
          {!criticAgent ? (
            <p className="mt-3 text-xs text-slate-500">
              Run the workflow to view real Critic Agent quality checks and recommendations.
            </p>
          ) : (
            <div className="mt-3 space-y-2 text-xs text-slate-700">
              <p>{String(criticAgent.output?.evaluation_summary ?? criticAgent.summary ?? "")}</p>
              {Array.isArray(criticAgent.output?.identified_weaknesses) &&
              criticAgent.output.identified_weaknesses.length > 0 ? (
                <div>
                  <p className="font-semibold text-slate-800">Weaknesses:</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-amber-800">
                    {Array.from(new Set(criticAgent.output.identified_weaknesses as string[])).map((w, idx) => (
                      <li key={`${idx}-${w}`}>{w}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {Array.isArray(criticAgent.output?.suggested_improvements) &&
              criticAgent.output.suggested_improvements.length > 0 ? (
                <div>
                  <p className="font-semibold text-slate-800">Suggested Improvements:</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-600">
                    {Array.from(new Set(criticAgent.output.suggested_improvements as string[])).map((imp, idx) => (
                      <li key={`${idx}-${imp}`}>{imp}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          )}
        </section>
      </div>

      {visualizations.length > 0 ? (
        <section className="space-y-4">
          <h2 className="text-base font-semibold text-slate-900">
            Interactive Plotly Visualizations ({visualizations.length})
          </h2>
          <div className="grid gap-5 lg:grid-cols-2">
            {visualizations.map((viz) => (
              <div
                key={viz.id}
                className="rounded-2xl border border-slate-200/90 bg-white p-4 shadow-xs"
              >
                <p className="mb-2 text-xs font-semibold text-slate-600">
                  {viz.title}
                </p>
                <PlotlyChart
                  data={viz.chart_data.data}
                  layout={viz.chart_data.layout}
                  height={320}
                />
              </div>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}

export default function AnalysisPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-slate-500">Loading analysis module...</div>}>
      <AnalysisContent />
    </Suspense>
  );
}
