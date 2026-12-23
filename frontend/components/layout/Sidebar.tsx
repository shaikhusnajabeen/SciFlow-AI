"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Atom,
  BookOpen,
  Database,
  FileText,
  FlaskConical,
  FolderKanban,
  GitBranch,
  LayoutDashboard,
  Settings,
  X,
} from "lucide-react";
import type { ComponentType } from "react";

interface NavItem {
  label: string;
  href: string;
  icon: ComponentType<{ className?: string }>;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", href: "/", icon: LayoutDashboard },
  { label: "Research Projects", href: "/projects", icon: FolderKanban },
  { label: "Literature Review", href: "/literature", icon: BookOpen },
  { label: "Datasets", href: "/datasets", icon: Database },
  { label: "AI Agent Workflow", href: "/workflow", icon: GitBranch },
  { label: "Experiments & Analysis", href: "/analysis", icon: FlaskConical },
  { label: "Research Reports", href: "/reports", icon: FileText },
  { label: "Settings", href: "/settings", icon: Settings },
];

interface SidebarProps {
  open: boolean;
  onClose: () => void;
  apiStatus: "checking" | "connected" | "disconnected";
}

export function Sidebar({ open, onClose, apiStatus }: SidebarProps) {
  const pathname = usePathname();

  const renderLink = (item: NavItem) => {
    const isActive =
      item.href === "/"
        ? pathname === "/"
        : item.href === "/projects"
        ? pathname.startsWith("/projects") || pathname.startsWith("/research")
        : pathname === item.href || pathname.startsWith(`${item.href}/`);
    const Icon = item.icon;

    return (
      <Link
        key={item.href}
        href={item.href}
        onClick={onClose}
        className={`group flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
          isActive
            ? "bg-blue-50 text-blue-700 ring-1 ring-inset ring-blue-100"
            : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-900"
        }`}
      >
        <Icon
          className={`h-4 w-4 shrink-0 ${
            isActive
              ? "text-blue-600"
              : "text-slate-400 group-hover:text-slate-600"
          }`}
        />
        <span className="truncate">{item.label}</span>
      </Link>
    );
  };

  const content = (
    <div className="flex h-full flex-col border-r border-slate-200/90 bg-white">
      <div className="flex h-16 items-center justify-between border-b border-slate-100 px-5">
        <Link href="/" onClick={onClose} className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-purple-600 text-white shadow-sm">
            <Atom className="h-5 w-5" />
          </div>
          <div className="leading-tight">
            <p className="text-sm font-bold tracking-tight text-slate-900">
              SciFlow AI
            </p>
            <p className="text-[11px] font-medium text-slate-500">
              Research Platform
            </p>
          </div>
        </Link>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close navigation menu"
          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-5">
        <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          Platform Navigation
        </p>
        <div className="space-y-1">{NAV_ITEMS.map(renderLink)}</div>
      </nav>

      <div className="border-t border-slate-100 p-4">
        <div className="rounded-xl bg-slate-50 p-3 ring-1 ring-inset ring-slate-200/70">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-700">
              Backend API
            </span>
            <span
              className={`inline-flex items-center gap-1.5 text-[11px] font-semibold ${
                apiStatus === "connected"
                  ? "text-emerald-700"
                  : apiStatus === "disconnected"
                  ? "text-rose-600"
                  : "text-slate-500"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  apiStatus === "connected"
                    ? "bg-emerald-500"
                    : apiStatus === "disconnected"
                    ? "bg-rose-500"
                    : "animate-pulse bg-slate-400"
                }`}
              />
              {apiStatus === "connected"
                ? "Online"
                : apiStatus === "disconnected"
                ? "Offline"
                : "Checking"}
            </span>
          </div>
          <p className="mt-1 text-[11px] text-slate-500">
            Phase 4 · Full-Stack v0.3.0
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden w-64 shrink-0 print:hidden lg:block">
        {content}
      </aside>
      {open ? (
        <div className="fixed inset-0 z-50 flex print:hidden lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/35 backdrop-blur-[1px]"
            onClick={onClose}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 max-w-[80vw] shadow-xl">
            {content}
          </aside>
        </div>
      ) : null}
    </>
  );
}
