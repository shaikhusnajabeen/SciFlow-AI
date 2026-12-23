import Link from "next/link";
import { ArrowLeft, CalendarClock, CheckCircle2, Cpu } from "lucide-react";

import type { RoadmapModule } from "@/types";

interface PlaceholderViewProps {
  module: RoadmapModule;
}

export function PlaceholderView({ module }: PlaceholderViewProps) {
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link
        href="/"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 transition-colors hover:text-blue-700"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Dashboard
      </Link>

      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs sm:p-8">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-purple-50 px-3 py-1 text-xs font-semibold text-purple-700 ring-1 ring-inset ring-purple-600/20">
            <CalendarClock className="h-3.5 w-3.5" />
            Scheduled for {module.phase}
          </span>
          <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
            Placeholder Navigation
          </span>
        </div>

        <h1 className="mt-4 text-2xl font-semibold tracking-tight text-slate-900">
          {module.title}
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600">
          {module.summary}
        </p>

        <div className="mt-6 rounded-xl border border-blue-100 bg-blue-50/60 p-4 text-sm text-blue-900">
          <strong>Phase 1 Scope Notice:</strong> This module is intentionally
          unimplemented in Phase 1. No mock data, simulated agent output, or
          placeholder actions are shown here.
        </div>

        <div className="mt-8 grid gap-6 md:grid-cols-2">
          <section className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Cpu className="h-4 w-4 text-purple-600" />
              Planned Components / Agents
            </div>
            <ul className="mt-3 space-y-2 text-sm text-slate-600">
              {module.plannedAgents.map((agent) => (
                <li key={agent} className="flex items-center gap-2">
                  <span className="h-1.5 w-1.5 rounded-full bg-purple-500" />
                  {agent}
                </li>
              ))}
            </ul>
          </section>

          <section className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <CheckCircle2 className="h-4 w-4 text-blue-600" />
              Planned Deliverables
            </div>
            <ul className="mt-3 space-y-2 text-sm text-slate-600">
              {module.deliverables.map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-500" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
