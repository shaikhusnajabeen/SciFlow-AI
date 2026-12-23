"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  BookOpen,
  ExternalLink,
  Loader2,
  Search,
} from "lucide-react";

import { EmptyState } from "@/components/common/EmptyState";
import { ProjectSelector } from "@/components/common/ProjectSelector";
import {
  fetchResearchLiterature,
  fetchResearchProjects,
  searchLiterature,
} from "@/services/api";
import type { LiteratureSearchResponse, ResearchPaper, ResearchProject } from "@/types";

const AVAILABLE_SOURCES = [
  { id: "openalex", label: "OpenAlex" },
  { id: "crossref", label: "Crossref" },
  { id: "semantic_scholar", label: "Semantic Scholar" },
];

function LiteratureContent() {
  const searchParams = useSearchParams();
  const initialId = Number(searchParams.get("projectId")) || null;

  const [projects, setProjects] = useState<ResearchProject[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(initialId);
  const [papers, setPapers] = useState<ResearchPaper[]>([]);
  const [query, setQuery] = useState("");
  const [sources, setSources] = useState<string[]>(["openalex", "crossref", "semantic_scholar"]);
  const [lastSearch, setLastSearch] = useState<LiteratureSearchResponse | null>(null);

  const [loadingProjects, setLoadingProjects] = useState(true);
  const [loadingPapers, setLoadingPapers] = useState(false);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchResearchProjects()
      .then((list) => {
        setProjects(list);
        if (!initialId && list.length > 0) {
          setSelectedId(list[0].id);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Unable to load projects."))
      .finally(() => setLoadingProjects(false));
  }, [initialId]);

  const loadPapers = useCallback(async (projectId: number) => {
    setLoadingPapers(true);
    setError(null);
    try {
      const data = await fetchResearchLiterature(projectId);
      setPapers(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch stored literature.");
    } finally {
      setLoadingPapers(false);
    }
  }, []);

  useEffect(() => {
    if (selectedId) {
      const project = projects.find((p) => p.id === selectedId);
      if (project && !query) {
        setQuery(project.research_question);
      }
      void loadPapers(selectedId);
    }
  }, [selectedId, projects, loadPapers]); // eslint-disable-line react-hooks/exhaustive-deps

  const toggleSource = (id: string) => {
    setSources((prev) =>
      prev.includes(id) ? prev.filter((s) => s !== id) : [...prev, id]
    );
  };

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedId) return;
    if (sources.length === 0) {
      setError("Select at least one literature source.");
      return;
    }
    setSearching(true);
    setError(null);
    try {
      const res = await searchLiterature(selectedId, {
        query: query.trim() || undefined,
        sources,
        limit_per_source: 5,
        max_results: 15,
      });
      setLastSearch(res);
      await loadPapers(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Literature search failed.");
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Literature Review
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Search real scholarly APIs (OpenAlex, Crossref, Semantic Scholar). All records are persisted in SQLite with DOI deduplication—no citations are fabricated.
        </p>
      </div>

      <ProjectSelector
        projects={projects}
        selectedId={selectedId}
        onSelect={(id) => {
          setSelectedId(id);
          setLastSearch(null);
          const proj = projects.find((p) => p.id === id);
          if (proj) setQuery(proj.research_question);
        }}
        loading={loadingProjects}
      />

      {selectedId ? (
        <form
          onSubmit={handleSearch}
          className="space-y-4 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs"
        >
          <div className="flex flex-col gap-3 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Enter scientific search query..."
                className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-4 text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
              />
            </div>
            <button
              type="submit"
              disabled={searching}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-blue-700 disabled:opacity-60"
            >
              {searching ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Searching...
                </>
              ) : (
                <>
                  <Search className="h-4 w-4" />
                  Search Papers
                </>
              )}
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600">
            <span className="font-semibold uppercase tracking-wider text-slate-400">
              Sources:
            </span>
            {AVAILABLE_SOURCES.map((src) => (
              <label key={src.id} className="inline-flex cursor-pointer items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={sources.includes(src.id)}
                  onChange={() => toggleSource(src.id)}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
                {src.label}
              </label>
            ))}
          </div>
        </form>
      ) : null}

      {lastSearch ? (
        <div className="rounded-xl border border-blue-100 bg-blue-50/70 p-4 text-xs text-blue-900">
          <p className="font-semibold">
            Search completed: {lastSearch.stored_count} new paper(s) saved ({lastSearch.total_before_dedup} fetched, {lastSearch.duplicates_removed} duplicate(s) removed).
          </p>
          {Object.keys(lastSearch.source_errors).length > 0 ? (
            <ul className="mt-2 list-disc space-y-1 pl-4 text-amber-800">
              {Object.entries(lastSearch.source_errors).map(([src, msg]) => (
                <li key={src}>
                  <strong>{src}:</strong> {msg}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}

      {error ? (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      ) : null}

      {loadingPapers ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-32 animate-pulse rounded-2xl bg-slate-200/70" />
          ))}
        </div>
      ) : papers.length === 0 ? (
        <EmptyState
          icon={<BookOpen className="h-6 w-6" />}
          title="No stored literature papers yet"
          description="Run a search above to retrieve real scientific papers from OpenAlex, Crossref, or Semantic Scholar for the selected project."
        />
      ) : (
        <div className="space-y-4">
          <p className="text-xs font-medium text-slate-500">
            Showing {papers.length} stored real paper(s) (targeted search, not a complete systematic review).
          </p>
          {papers.map((paper) => {
            const rel = paper.relevance_information;
            return (
              <article
                key={paper.id}
                className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <h2 className="text-base font-semibold text-slate-900">
                      {paper.title}
                    </h2>
                    <p className="mt-1 text-xs text-slate-500">
                      {paper.authors && paper.authors.length > 0
                        ? paper.authors.join(", ")
                        : "Authors not provided"}
                      {paper.publication_year ? ` · ${paper.publication_year}` : " · Year unavailable"}
                      {paper.venue ? ` · ${paper.venue}` : ""}
                    </p>
                  </div>
                  <div className="flex shrink-0 flex-wrap items-center gap-2">
                    <span className="rounded-full bg-purple-50 px-2.5 py-0.5 text-[11px] font-semibold uppercase text-purple-700">
                      {paper.source}
                    </span>
                    {typeof rel?.relevance_score === "number" ? (
                      <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700">
                        Score: {rel.relevance_score.toFixed(2)}
                      </span>
                    ) : null}
                  </div>
                </div>

                <p className="mt-3 text-sm leading-6 text-slate-700">
                  {paper.abstract ? (
                    paper.abstract
                  ) : (
                    <span className="italic text-slate-400">
                      Abstract unavailable from the source API.
                    </span>
                  )}
                </p>

                <div className="mt-4 flex flex-wrap items-center gap-4 border-t border-slate-100 pt-3 text-xs text-slate-500">
                  <span>
                    <strong>DOI:</strong> {paper.doi ?? "Unavailable"}
                  </span>
                  {typeof rel?.citation_count === "number" ? (
                    <span>
                      <strong>Citations:</strong> {rel.citation_count}
                    </span>
                  ) : null}
                  {paper.source_url ? (
                    <a
                      href={paper.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 font-semibold text-blue-600 hover:text-blue-700"
                    >
                      Open Source
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  ) : null}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function LiteraturePage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-slate-500">Loading literature module...</div>}>
      <LiteratureContent />
    </Suspense>
  );
}
