import type { ReactNode } from "react";

interface StatCardProps {
  label: string;
  value: string | number;
  helperText: string;
  icon: ReactNode;
  accent?: "blue" | "purple" | "emerald";
}

const ACCENT_STYLES = {
  blue: "bg-blue-50 text-blue-600 ring-blue-100",
  purple: "bg-purple-50 text-purple-600 ring-purple-100",
  emerald: "bg-emerald-50 text-emerald-600 ring-emerald-100",
};

export function StatCard({
  label,
  value,
  helperText,
  icon,
  accent = "blue",
}: StatCardProps) {
  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs transition-shadow hover:shadow-sm">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-slate-500">{label}</p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
            {value}
          </p>
        </div>
        <div
          className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ring-1 ring-inset ${ACCENT_STYLES[accent]}`}
        >
          {icon}
        </div>
      </div>
      <p className="mt-3 text-xs text-slate-500">{helperText}</p>
    </div>
  );
}
