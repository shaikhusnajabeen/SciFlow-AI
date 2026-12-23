# Final Project Presentation & Viva Preparation Pack

## A. Project Explanation

- **What it does:** SciFlow AI is a full-stack Agentic AI platform that coordinates **seven specialized AI agents** using **LangGraph** to assist the end-to-end scientific research lifecycle—from project scoping and real scholarly literature retrieval to CSV dataset cleaning, statistical experimentation, methodological critique, and 14-section preliminary reporting.
- **Why it is needed & problem solved:** Researchers routinely juggle disconnected tools for paper search, spreadsheet cleaning, statistics scripts, visualization, and report drafting. This creates friction, weak reproducibility, and risk of unverified claims.
- **How the seven agents collaborate:** The **Research Lead** plans tasks → **Literature Agent** gathers real papers → **Data Agent** validates/cleans CSV metadata → **Hypothesis Agent** frames testable `H0`/`H1` → **Experiment Agent** runs real Python statistics (never LLM math!) → **Critic Agent** audits quality and triggers a bounded revision loop if needed → **Report Agent** compiles a transparent 14-section report.
- **Scientific integrity:** Unlike generic chatbots, SciFlow AI **never fabricates papers, citations, sample rows, or p-values**. Missing inputs remain explicitly marked pending, correlation is distinguished from causation, and all numbers come from Pandas, NumPy, SciPy, and Statsmodels.

## B. Architecture Explanation

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, **React Flow** (`@xyflow/react`) for the interactive 7-agent graph, **Plotly.js** for real interactive charts, and **SSE** (`EventSource`) for real backend status updates.
- **Backend:** FastAPI + Pydantic v2 + SQLAlchemy 2.0 + modular services (`llm_service`, `literature_service`, `dataset_service`, `statistics_service`, `visualization_service`).
- **AI & Orchestration:** LangGraph `StateGraph` managing shared `ResearchState`, per-node error boundaries, conditional routing, and a strict `max_revisions` loop cap. Supports Groq, OpenAI, and Anthropic with automatic failover and honest offline fallback.
- **Database:** SQLite (8 normalized relational tables with JSON columns), designed for drop-in PostgreSQL migration via `DATABASE_URL`.
- **External APIs:** OpenAlex, Crossref, Semantic Scholar (literature); Groq, OpenAI, Anthropic (optional LLMs).

## C. Live Demonstration Script (10 Steps)

1. **Open the Dashboard (`http://localhost:3000`):** Highlight the live SQLite KPI cards, LLM mode indicator (`Offline Fallback` or `LLM Ready`), and `Backend API: Online` badge.
2. **Create a Research Project (`/research/new`):** Title: *Physical Activity and Sleep Quality Study*; Question: *"Is there a relationship between physical activity and sleep quality among college students?"*
3. **Retrieve Scientific Literature (`/literature`):** Click **Search Papers** (with internet) to show live OpenAlex/Crossref/Semantic Scholar deduplicated results, DOIs, and relevance scores.
4. **Upload a Dataset (`/datasets`):** Upload a CSV containing `student_id`, `weekly_activity_minutes`, `sleep_quality_score` (with a duplicate and a missing value). Show detected missing/duplicate counts.
5. **Clean the Dataset:** Apply cleaning (`drop_rows` + remove duplicates) and toggle **Original** vs **Cleaned** preview to prove raw data preservation.
6. **Run the AI Research Workflow (`/workflow`):** Click **Run Research Workflow** and point out the live SSE status stream updating the 7 React Flow nodes.
7. **Inspect Agents:** Click **Critic Agent** and **Experiment Agent** nodes to show structured JSON outputs, durations, and execution logs.
8. **View Statistical Analysis (`/analysis`):** Show descriptive statistics, Pearson correlation (emphasizing correlation ≠ causation), OLS regression (`R²`, `Adj R²`, p-values, 95% CI, warnings), and interactive Plotly charts (histogram, box plot, scatter + OLS fit, heatmap, residuals).
9. **Review Hypothesis & Critic Feedback:** Highlight `H0`/`H1`, `alpha=0.05`, statistical vs. practical significance, and Critic recommendations.
10. **View & Download Final Report (`/reports`):** Display the 14-section report (noting preliminary banner if any input was pending), click **Download .md**, and show **Print** view.

## D. Viva Questions & Answers (32 Q&As)

1. **What is Generative AI?** AI systems (such as LLMs) that generate new text, code, or structured content based on patterns learned from training data.
2. **What is Agentic AI?** AI systems that pursue goals autonomously by planning, calling tools, maintaining state, reflecting on results, and collaborating across steps.
3. **How is a multi-agent system different from a single prompt?** Responsibilities are split into specialized roles with distinct prompts, tools, validation rules, and structured handoffs, making workflows more auditable and reliable.
4. **Why did you use seven specialized agents?** Each mirrors a real stage of scientific research: planning, literature review, data engineering, hypothesis formulation, experimentation, peer-style critique, and reporting.
5. **What is LangGraph?** A framework for building stateful, cyclic multi-agent workflows as directed graphs (`StateGraph`) with nodes, edges, conditional routing, and shared state.
6. **Why use LangGraph instead of a simple Python loop?** It gives explicit state contracts, conditional branching (such as Critic revision routing), recursion limits, and clean separation of each agent node.
7. **How do you prevent infinite loops in the Critic revision cycle?** Two guardrails: `Critic Agent` caps revisions at `max_revisions` (default `2`), and LangGraph enforces a hard `recursion_limit`.
8. **What happens if no LLM API key is configured?** The system switches transparently to **offline fallback mode**: planning, data cleaning, real Python statistics, rule-based critique, and 14-section report compilation still run, while LLM hypothesis generation is honestly marked `skipped`.
9. **How do you handle LLM provider failures or rate limits?** `LLMService` retries transient failures with backoff, redacts API keys from errors, and automatically fails over to the next configured provider (Groq → OpenAI → Anthropic).
10. **Why shouldn't an LLM perform statistical calculations directly?** LLMs predict tokens probabilistically and can hallucinate numbers. All statistics here are computed deterministically by Pandas, NumPy, SciPy, and Statsmodels.
11. **What is FastAPI and why choose it?** A modern, high-performance Python web framework with automatic Pydantic validation, async/SSE support, and built-in OpenAPI/Swagger documentation.
12. **What is Pydantic?** A Python library that validates data types and constraints at runtime using type hints, used for API schemas, settings, and structured LLM outputs.
13. **What is Next.js?** A React framework providing App Router navigation, TypeScript integration, server/client rendering, and optimized production builds.
14. **What is React Flow (`@xyflow/react`) used for?** Rendering the interactive 7-agent directed workflow graph with custom status nodes, revision-loop edges, zoom/pan controls, and click-to-inspect details.
15. **What is Plotly.js used for?** Rendering interactive, JSON-driven scientific charts (histograms, box plots, scatter plots with OLS lines, correlation heatmaps, and residual diagnostics) directly from backend data.
16. **What are Server-Sent Events (SSE)?** A lightweight unidirectional HTTP streaming protocol (`text/event-stream`) allowing FastAPI to push real database-backed workflow updates to the browser without manual polling.
17. **Why SQLite in development and PostgreSQL for production?** SQLite needs zero setup and is ideal for local demos and testing, while SQLAlchemy lets us switch `DATABASE_URL` to PostgreSQL for concurrent multi-user production scaling.
18. **How do you prevent SQL injection?** Every database query goes through SQLAlchemy ORM parameterized queries—never raw concatenated SQL strings.
19. **What is Pandas used for in this project?** Loading CSVs, detecting semantic column types, identifying missing values/duplicates, applying explicit cleaning strategies, and preparing tables for statistics.
20. **What is NumPy used for?** Fast numerical arrays, handling `NaN`/`Inf` safely, and backing Pandas/SciPy/Statsmodels vector computations.
21. **What is SciPy used for?** Statistical inference functions including `scipy.stats.pearsonr` and `scipy.stats.spearmanr` returning correlation coefficients and p-values.
22. **What is Statsmodels used for?** Fitting Ordinary Least Squares (OLS) regression models and computing standard errors, t-stats, p-values, confidence intervals, Jarque-Bera, Durbin-Watson, and Breusch-Pagan diagnostics.
23. **What is the difference between Pearson and Spearman correlation?** Pearson measures *linear* association between continuous variables; Spearman measures *monotonic* rank-based association and is more robust to outliers and non-linearity.
24. **Does correlation prove causation?** No. Correlation measures statistical association only; confounding variables or reverse causality can produce strong correlations without causal effect.
25. **What are `H0` and `H1`?** `H0` (null hypothesis) assumes no effect/association; `H1` (alternative hypothesis) proposes a non-zero relationship to test against evidence.
26. **What does a p-value mean?** The probability of observing a test statistic at least as extreme as the sample result assuming `H0` is true.
27. **What happens if `p >= 0.05`?** We *fail to reject `H0`*—we do **not** claim `H0` is proven true, because low sample size or noise may hide a real effect.
28. **What is the difference between statistical significance and practical significance?** Statistical significance depends on p-value (and sample size); practical significance asks whether the effect size (`r`, `R²`, slope) actually matters in the real world.
29. **What are `R²` and Adjusted `R²`?** `R²` is the proportion of variance in the outcome explained by predictors; Adjusted `R²` penalizes adding unhelpful predictors.
30. **Which real literature APIs are integrated and how are duplicates handled?** OpenAlex, Crossref, and Semantic Scholar. Results are deduplicated by normalized DOI first, then normalized title, keeping the richest metadata record.
31. **How is CSV file upload secured?** Extension check (`.csv`), byte size limit, null-byte binary rejection, filename sanitization, UUID storage names, path-traversal check (`is_relative_to`), and preserving raw originals separately from cleaned files.
32. **What are the current limitations of the platform?** No user authentication/multi-tenancy yet, local SQLite/filesystem storage in dev, external API/LLM availability depends on internet and keys, and `next@15.2.4` should be upgraded to a patched 15.x release (CVE-2025-66478).
