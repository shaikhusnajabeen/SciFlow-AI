"use client";

import Link from "next/link";
import { Menu, Plus } from "lucide-react";

interface TopBarProps {
  onMenuClick: () => void;
}

export function TopBar({ onMenuClick }: TopBarProps) {
  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur-sm print:hidden sm:px-6 lg:px-8">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Open navigation menu"
          className="rounded-lg p-2 text-slate-600 transition-colors hover:bg-slate-100 lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div className="hidden sm:block">
          <p className="text-sm font-semibold text-slate-900">
            AI-Powered Scientific Research Automation
          </p>
          <p className="text-xs text-slate-500">
            Multi-Agent Collaboration Platform · LangGraph + FastAPI + Next.js
          </p>
        </div>
      </div>

      <Link
        href="/research/new"
        className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-blue-700"
      >
        <Plus className="h-4 w-4" />
        <span>New Research</span>
      </Link>
    </header>
  );
}
