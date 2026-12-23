import Link from "next/link";
import { ArrowRight, Plus, Sparkles } from "lucide-react";

export function WelcomeBanner() {
  return (
    <section className="relative overflow-hidden rounded-2xl border border-blue-100 bg-gradient-to-br from-blue-700 via-blue-600 to-purple-700 p-6 text-white shadow-sm sm:p-8">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-white/10 blur-2xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-20 right-24 h-52 w-52 rounded-full bg-purple-300/20 blur-2xl"
      />

      <div className="relative z-10 flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-medium text-blue-50 backdrop-blur-xs">
            <Sparkles className="h-3.5 w-3.5" />
            Full-Stack Multi-Agent Platform · Phase 4
          </div>
          <h1 className="mt-3 text-2xl font-bold tracking-tight sm:text-3xl">
            Welcome to the Scientific Research Automation Platform
          </h1>
          <p className="mt-2.5 text-sm leading-6 text-blue-100 sm:text-[15px]">
            Coordinate seven specialized AI research agents across literature
            retrieval (OpenAlex, Crossref, Semantic Scholar), CSV dataset
            cleaning, statistical experimentation (SciPy &amp; Statsmodels),
            Plotly visualizations, Critic review loops, and 14-section reports.
          </p>
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-3">
          <Link
            href="/research/new"
            className="inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-blue-700 shadow-sm transition-colors hover:bg-blue-50"
          >
            <Plus className="h-4 w-4" />
            Create New Research
          </Link>
          <Link
            href="/workflow"
            className="inline-flex items-center gap-1.5 rounded-xl bg-white/10 px-4 py-2.5 text-sm font-medium text-white ring-1 ring-inset ring-white/25 transition-colors hover:bg-white/20"
          >
            Agent Workflow
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </section>
  );
}
