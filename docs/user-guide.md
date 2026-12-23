# User Guide

## 1. Starting the Application Locally (Windows PowerShell)

**Terminal 1 — Backend:**
```powershell
cd scientific-research-platform\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```
**Terminal 2 — Frontend:**
```powershell
cd scientific-research-platform\frontend
npm.cmd run dev
```
Open **http://localhost:3000** in your browser. Confirm the bottom-left sidebar badge shows **Backend API: Online**.

## 2. Step-by-Step Workflow

1. **Dashboard (`/`):** Review live SQLite counts (projects, completed projects, papers, datasets, experiments, reports), LLM mode (`LLM Ready` or `Offline Fallback`), and recent agent executions.
2. **Create Research Project (`/research/new` or `/projects`):** Enter a title, core scientific question (e.g., *"Is there a relationship between physical activity and sleep quality among college students?"*), and description, then submit.
3. **Literature Review (`/literature`):** Select the project, pick scholarly APIs (OpenAlex, Crossref, Semantic Scholar), and click **Search Papers**. Duplicates are removed by DOI/title; papers without abstracts clearly indicate unavailable abstracts.
4. **Datasets (`/datasets`):** Select the project, upload a `.csv` file, preview rows, inspect column types / missing counts / duplicate rows, choose a missing-value strategy, and click **Apply Cleaning**. Toggle **Original** vs **Cleaned** preview; the original file is never overwritten.
5. **AI Agent Workflow (`/workflow`):** Click **Run Research Workflow** to start the 7-agent LangGraph graph. Watch live status updates arrive over Server-Sent Events (SSE). Click any node in the React Flow canvas to inspect its structured JSON output, timing, summary, and errors.
6. **Experiments & Analysis (`/analysis`):** Run **Descriptive Stats**, **Pearson/Spearman Correlation**, **OLS Regression**, or the **Run Full Experiment Pipeline** button. Inspect statistical tables, causation disclaimers, model warnings, Hypothesis Agent evaluation, Critic Agent feedback, and interactive Plotly.js charts.
7. **Research Reports (`/reports`):** View the generated 14-section report, click **Download .md** to save the Markdown artifact, or click **Print** for a clean printable layout.
8. **Settings (`/settings`):** Inspect read-only backend status (database connection, LLM mode, active provider priority without secrets, literature APIs, upload/revision guardrails).
