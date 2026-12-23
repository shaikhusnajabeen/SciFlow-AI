"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Loader2,
  Send,
} from "lucide-react";

import { createResearchProject } from "@/services/api";
import type { ResearchProject } from "@/types";

export default function NewResearchPage() {
  const [title, setTitle] = useState("");
  const [researchQuestion, setResearchQuestion] = useState("");
  const [description, setDescription] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdProject, setCreatedProject] = useState<ResearchProject | null>(
    null
  );

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setCreatedProject(null);

    const cleanTitle = title.trim();
    const cleanQuestion = researchQuestion.trim();
    const cleanDescription = description.trim();

    if (cleanTitle.length < 3) {
      setError("Research title must be at least 3 characters long.");
      return;
    }
    if (cleanQuestion.length < 10) {
      setError("Research question must be at least 10 characters long.");
      return;
    }
    if (cleanDescription.length < 10) {
      setError("Research description must be at least 10 characters long.");
      return;
    }

    setSubmitting(true);
    try {
      const project = await createResearchProject({
        title: cleanTitle,
        research_question: cleanQuestion,
        description: cleanDescription,
      });
      setCreatedProject(project);
      setTitle("");
      setResearchQuestion("");
      setDescription("");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to create research project. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Link
        href="/"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 transition-colors hover:text-blue-700"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Dashboard
      </Link>

      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs sm:p-8">
        <div>
          <span className="inline-flex items-center rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700 ring-1 ring-inset ring-blue-600/20">
            Phase 1 · Project Registration
          </span>
          <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
            Create New Research Project
          </h1>
          <p className="mt-1.5 text-sm text-slate-600">
            Submit a research title, scientific question, and scope description.
            The record is validated by FastAPI and persisted to SQLite.
          </p>
        </div>

        {createdProject ? (
          <div
            role="status"
            className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900"
          >
            <div className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
              <div className="space-y-2">
                <p className="font-semibold">
                  Research project #{createdProject.id} created successfully
                </p>
                <p className="text-emerald-800">
                  &ldquo;{createdProject.title}&rdquo; has been saved with
                  status <strong className="capitalize">{createdProject.status}</strong>.
                </p>
                <div className="flex flex-wrap gap-3 pt-1">
                  <Link
                    href={`/research/${createdProject.id}`}
                    className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-emerald-800"
                  >
                    View Project Details
                  </Link>
                  <Link
                    href="/"
                    className="rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-emerald-800 ring-1 ring-inset ring-emerald-300 transition-colors hover:bg-emerald-100"
                  >
                    Return to Dashboard
                  </Link>
                </div>
              </div>
            </div>
          </div>
        ) : null}

        {error ? (
          <div
            role="alert"
            className="mt-6 flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
            <span>{error}</span>
          </div>
        ) : null}

        <form onSubmit={handleSubmit} className="mt-6 space-y-5" noValidate>
          <div>
            <div className="flex items-center justify-between">
              <label
                htmlFor="title"
                className="block text-sm font-medium text-slate-800"
              >
                Research Title <span className="text-rose-500">*</span>
              </label>
              <span className="text-xs text-slate-400">
                {title.length}/200
              </span>
            </div>
            <input
              id="title"
              name="title"
              type="text"
              required
              maxLength={200}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Transformer Models for Protein Solubility Prediction"
              className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            />
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label
                htmlFor="research_question"
                className="block text-sm font-medium text-slate-800"
              >
                Research Question <span className="text-rose-500">*</span>
              </label>
              <span className="text-xs text-slate-400">
                {researchQuestion.length}/2000
              </span>
            </div>
            <textarea
              id="research_question"
              name="research_question"
              required
              rows={3}
              maxLength={2000}
              value={researchQuestion}
              onChange={(e) => setResearchQuestion(e.target.value)}
              placeholder="e.g., Do pre-trained protein language model embeddings improve solubility classification over sequence-only baselines?"
              className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            />
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label
                htmlFor="description"
                className="block text-sm font-medium text-slate-800"
              >
                Research Description <span className="text-rose-500">*</span>
              </label>
              <span className="text-xs text-slate-400">
                {description.length}/5000
              </span>
            </div>
            <textarea
              id="description"
              name="description"
              required
              rows={5}
              maxLength={5000}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Outline background context, target datasets, scope, and intended evaluation criteria..."
              className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            />
          </div>

          <div className="flex flex-wrap items-center justify-end gap-3 border-t border-slate-100 pt-5">
            <Link
              href="/"
              className="rounded-xl px-4 py-2.5 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-100"
            >
              Cancel
            </Link>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Saving...
                </>
              ) : (
                <>
                  <Send className="h-4 w-4" />
                  Submit Research Project
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
