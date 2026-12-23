"use client";

import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Cpu, Database, Globe, Shield } from "lucide-react";

import { API_BASE_URL, fetchSettingsStatus } from "@/services/api";
import type { SettingsStatusResponse } from "@/types";

export default function SettingsPage() {
  const [status, setStatus] = useState<SettingsStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchSettingsStatus()
      .then(setStatus)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load settings status."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Settings &amp; System Status
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Read-only view of live backend configuration. API keys remain strictly on the server in <code className="rounded bg-slate-100 px-1 py-0.5 text-xs">backend/.env</code> and are never exposed to the browser.
        </p>
      </div>

      {error ? (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      ) : null}

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-36 animate-pulse rounded-2xl bg-slate-200/70" />
          ))}
        </div>
      ) : status ? (
        <div className="grid gap-5 md:grid-cols-2">
          <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Database className="h-4 w-4 text-blue-600" />
              Backend &amp; Database
            </h2>
            <dl className="mt-4 space-y-2 text-sm text-slate-700">
              <div className="flex justify-between"><dt className="text-slate-500">API URL</dt><dd className="font-mono text-xs">{API_BASE_URL}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Version</dt><dd className="font-mono text-xs">{status.version}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Dialect</dt><dd className="uppercase">{status.database.dialect}</dd></div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Connection</dt>
                <dd className="inline-flex items-center gap-1.5 font-semibold text-emerald-700">
                  <CheckCircle2 className="h-4 w-4" />
                  {status.database.connected ? "Connected" : "Disconnected"}
                </dd>
              </div>
            </dl>
          </section>

          <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Cpu className="h-4 w-4 text-purple-600" />
              LLM Providers
            </h2>
            <dl className="mt-4 space-y-2 text-sm text-slate-700">
              <div className="flex justify-between">
                <dt className="text-slate-500">Execution Mode</dt>
                <dd className="font-semibold uppercase">{status.llm_provider_status.execution_mode}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Active Priority</dt>
                <dd className="font-mono text-xs">
                  {status.llm_provider_status.active_provider_order.length > 0
                    ? status.llm_provider_status.active_provider_order.join(", ")
                    : "None (offline fallback)"}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Timeout / Retries</dt>
                <dd>{status.llm_provider_status.timeout_seconds}s / {status.llm_provider_status.max_retries}</dd>
              </div>
            </dl>
          </section>

          <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Globe className="h-4 w-4 text-blue-600" />
              Literature APIs
            </h2>
            <ul className="mt-4 space-y-2 text-sm text-slate-700">
              <li>OpenAlex API: <strong className="text-emerald-700">Enabled</strong></li>
              <li>Crossref API: <strong className="text-emerald-700">Enabled</strong></li>
              <li>
                Semantic Scholar API: <strong className="text-emerald-700">Enabled</strong>{" "}
                <span className="text-xs text-slate-500">
                  ({status.literature_sources.semantic_scholar_key_configured ? "API key set" : "public tier"})
                </span>
              </li>
              <li className="text-xs text-slate-500">
                Timeout: {status.limits.literature_timeout_seconds}s · Max per source: {status.limits.literature_max_results_per_source}
              </li>
            </ul>
          </section>

          <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Shield className="h-4 w-4 text-emerald-600" />
              Safety &amp; Guardrails
            </h2>
            <dl className="mt-4 space-y-2 text-sm text-slate-700">
              <div className="flex justify-between"><dt className="text-slate-500">Max CSV Upload Size</dt><dd>{status.limits.max_upload_size_mb} MB</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Max Critic Revisions</dt><dd>{status.limits.max_workflow_revisions}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Default Alpha (α)</dt><dd>{status.limits.default_significance_level}</dd></div>
            </dl>
          </section>
        </div>
      ) : null}
    </div>
  );
}
