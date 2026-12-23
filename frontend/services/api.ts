import type {
  AgentExecutionRecord,
  AgentLogsResponse,
  ApiErrorDetail,
  CorrelationStatsResult,
  DashboardSummary,
  DatasetCleanPayload,
  DatasetCleanResponse,
  DatasetPreviewResponse,
  DatasetRecord,
  DescriptiveStatsResult,
  ExperimentalResultRecord,
  HealthResponse,
  LiteratureSearchResponse,
  OLSRegressionResult,
  ResearchCreatePayload,
  ResearchPaper,
  ResearchProject,
  ResearcherHypothesisResponse,
  ResearcherHypothesisUpsertPayload,
  SettingsStatusResponse,
  VisualizationRecord,
  WorkflowDetailResponse,
  WorkflowRunResponse,
} from "@/types";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as {
      detail?: string | ApiErrorDetail[];
    };
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      return data.detail
        .map((item) => {
          const field = item.loc?.filter((p) => p !== "body").join(".") ?? "field";
          return `${field}: ${item.msg ?? "Invalid value"}`;
        })
        .join("; ");
    }
  } catch {
    // Fallback to HTTP status text when response body is not JSON.
  }
  return `Request failed with status ${response.status}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  let response: Response;

  const isFormData =
    typeof FormData !== "undefined" && init?.body instanceof FormData;

  try {
    response = await fetch(url, {
      ...init,
      headers: {
        ...(isFormData ? {} : { "Content-Type": "application/json" }),
        ...(init?.headers ?? {}),
      },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      `Unable to reach the backend API at ${API_BASE_URL}. Confirm FastAPI is running.`,
      0
    );
  }

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(message, response.status);
  }

  return (await response.json()) as T;
}

// Health, Dashboard & Settings
export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/api/health");
}

export function fetchDashboardSummary(): Promise<DashboardSummary> {
  return request<DashboardSummary>("/api/dashboard/summary");
}

export function fetchSettingsStatus(): Promise<SettingsStatusResponse> {
  return request<SettingsStatusResponse>("/api/settings/status");
}

// Research Projects
export function fetchResearchProjects(): Promise<ResearchProject[]> {
  return request<ResearchProject[]>("/api/research");
}

export function fetchResearchById(id: number): Promise<ResearchProject> {
  return request<ResearchProject>(`/api/research/${id}`);
}

export function createResearchProject(
  payload: ResearchCreatePayload
): Promise<ResearchProject> {
  return request<ResearchProject>("/api/research", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// Literature
export function searchLiterature(
  researchId: number,
  payload: {
    query?: string;
    sources?: string[];
    limit_per_source?: number;
    max_results?: number;
  }
): Promise<LiteratureSearchResponse> {
  return request<LiteratureSearchResponse>(
    `/api/research/${researchId}/literature/search`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function fetchResearchLiterature(
  researchId: number
): Promise<ResearchPaper[]> {
  return request<ResearchPaper[]>(`/api/research/${researchId}/literature`);
}

// Datasets
export function uploadDatasetCsv(
  researchId: number,
  file: File
): Promise<DatasetRecord> {
  const formData = new FormData();
  formData.append("file", file);
  return request<DatasetRecord>(`/api/research/${researchId}/datasets/upload`, {
    method: "POST",
    body: formData,
  });
}

export function fetchResearchDatasets(
  researchId: number
): Promise<DatasetRecord[]> {
  return request<DatasetRecord[]>(`/api/research/${researchId}/datasets`);
}

export function fetchDatasetPreview(
  datasetId: number,
  rows = 20,
  useCleaned = false
): Promise<DatasetPreviewResponse> {
  const params = new URLSearchParams({
    rows: String(rows),
    use_cleaned: String(useCleaned),
  });
  return request<DatasetPreviewResponse>(
    `/api/datasets/${datasetId}/preview?${params.toString()}`
  );
}

export function cleanDataset(
  datasetId: number,
  payload: DatasetCleanPayload
): Promise<DatasetCleanResponse> {
  return request<DatasetCleanResponse>(`/api/datasets/${datasetId}/clean`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// Statistical Analysis
export function runDescriptiveStats(
  datasetId: number,
  payload: { columns?: string[]; use_cleaned?: boolean } = {}
): Promise<DescriptiveStatsResult> {
  return request<DescriptiveStatsResult>(
    `/api/datasets/${datasetId}/statistics/descriptive`,
    { method: "POST", body: JSON.stringify(payload) }
  );
}

export function runCorrelationStats(
  datasetId: number,
  payload: {
    columns?: string[];
    method: "pearson" | "spearman";
    significance_level?: number;
    use_cleaned?: boolean;
  }
): Promise<CorrelationStatsResult> {
  return request<CorrelationStatsResult>(
    `/api/datasets/${datasetId}/statistics/correlation`,
    { method: "POST", body: JSON.stringify(payload) }
  );
}

export function runOLSRegression(
  datasetId: number,
  payload: {
    dependent_variable: string;
    independent_variables: string[];
    missing_policy?: "drop" | "raise";
    significance_level?: number;
    use_cleaned?: boolean;
  }
): Promise<OLSRegressionResult> {
  return request<OLSRegressionResult>(
    `/api/datasets/${datasetId}/statistics/regression`,
    { method: "POST", body: JSON.stringify(payload) }
  );
}

// Agents & LangGraph Workflow
export function runAgentWorkflow(
  researchId: number,
  payload?: { max_revisions?: number }
): Promise<WorkflowRunResponse> {
  return request<WorkflowRunResponse>(`/api/research/${researchId}/run`, {
    method: "POST",
    body: JSON.stringify(payload ?? {}),
  });
}

export function fetchResearchAgents(
  researchId: number
): Promise<AgentExecutionRecord[]> {
  return request<AgentExecutionRecord[]>(`/api/research/${researchId}/agents`);
}

export function fetchResearchWorkflow(
  researchId: number
): Promise<WorkflowDetailResponse> {
  return request<WorkflowDetailResponse>(
    `/api/research/${researchId}/workflow`
  );
}

export function fetchResearchAgentLogs(
  researchId: number
): Promise<AgentLogsResponse> {
  return request<AgentLogsResponse>(`/api/research/${researchId}/agent-logs`);
}

export function getWorkflowStreamUrl(researchId: number): string {
  return `${API_BASE_URL}/api/research/${researchId}/workflow/stream`;
}

// Full Experiment Pipeline & Visualizations
export function runFullExperiment(
  researchId: number,
  payload: {
    dataset_id?: number;
    use_literature_api?: boolean;
    significance_level?: number;
    max_revisions?: number;
  } = {}
): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>(
    `/api/research/${researchId}/experiments/run`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function fetchResearchExperiments(
  researchId: number
): Promise<ExperimentalResultRecord[]> {
  return request<ExperimentalResultRecord[]>(
    `/api/research/${researchId}/experiments`
  );
}

export function fetchResearchVisualizations(
  researchId: number
): Promise<VisualizationRecord[]> {
  return request<VisualizationRecord[]>(
    `/api/research/${researchId}/visualizations`
  );
}

export function getReportDownloadUrl(researchId: number): string {
  return `${API_BASE_URL}/api/research/${researchId}/report/download`;
}

// Researcher-Authored Hypotheses (Stage 1 & 2 API)
export async function fetchResearcherHypothesis(
  researchId: number
): Promise<ResearcherHypothesisResponse | null> {
  try {
    return await request<ResearcherHypothesisResponse>(
      `/api/research/${researchId}/hypothesis`
    );
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      return null;
    }
    throw err;
  }
}

export function saveResearcherHypothesis(
  researchId: number,
  payload: ResearcherHypothesisUpsertPayload
): Promise<ResearcherHypothesisResponse> {
  return request<ResearcherHypothesisResponse>(
    `/api/research/${researchId}/hypothesis`,
    {
      method: "PUT",
      body: JSON.stringify(payload),
    }
  );
}
