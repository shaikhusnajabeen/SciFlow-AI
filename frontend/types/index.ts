export type ResearchStatus = "draft" | "active" | "completed" | "archived";

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  database: string;
}

export interface ResearchProject {
  id: number;
  title: string;
  research_question: string;
  description: string;
  status: ResearchStatus | string;
  created_at: string;
  updated_at: string;
}

export interface ResearchCreatePayload {
  title: string;
  research_question: string;
  description: string;
}

export interface ApiErrorDetail {
  loc?: Array<string | number>;
  msg?: string;
  type?: string;
}

export interface LLMProviderStatus {
  configured: boolean;
  preferred_provider: string | null;
  active_provider_order: string[];
  configured_model_override: string | null;
  timeout_seconds: number;
  max_retries: number;
  execution_mode: "llm" | "offline" | string;
}

export interface DashboardCounts {
  total_projects: number;
  active_projects: number;
  completed_projects: number;
  total_literature_papers: number;
  total_datasets: number;
  total_experiments: number;
  total_reports: number;
  total_workflows: number;
  completed_workflows: number;
}

export interface RecentAgentExecutionItem {
  id: number;
  research_id: number;
  research_title: string;
  workflow_run_id: number;
  agent_name: string;
  status: string;
  execution_mode: string;
  execution_time: number;
  summary: string | null;
  executed_at: string | null;
}

export interface RecentWorkflowItem {
  id: number;
  research_id: number;
  research_title: string;
  status: string;
  execution_mode: string;
  quality_status: string | null;
  revision_count: number;
  started_at: string | null;
  completed_at: string | null;
}

export interface DashboardSummary {
  counts: DashboardCounts;
  recent_agent_executions: RecentAgentExecutionItem[];
  recent_workflows: RecentWorkflowItem[];
  llm_provider_status: LLMProviderStatus;
}

export interface SettingsStatusResponse {
  app_name: string;
  version: string;
  environment: string;
  database: {
    dialect: string;
    connected: boolean;
  };
  llm_provider_status: LLMProviderStatus;
  limits: {
    max_upload_size_mb: number;
    max_workflow_revisions: number;
    default_significance_level: number;
    literature_timeout_seconds: number;
    literature_max_results_per_source: number;
  };
  literature_sources: {
    openalex: boolean;
    crossref: boolean;
    semantic_scholar: boolean;
    semantic_scholar_key_configured: boolean;
    polite_contact_email_configured: boolean;
  };
}

export interface ResearchPaper {
  id: number;
  research_id: number;
  paper_id: string | null;
  title: string;
  authors: string[] | null;
  abstract: string | null;
  publication_year: number | null;
  doi: string | null;
  source: string;
  source_url: string | null;
  venue: string | null;
  relevance_information: {
    relevance_score?: number;
    matched_title_terms?: string[];
    matched_abstract_terms?: string[];
    abstract_available?: boolean;
    citation_count?: number | null;
    ranking_method?: string;
  } | null;
  created_at: string;
}

export interface LiteratureSearchResponse {
  query: string;
  search_terms: string[];
  sources_queried: string[];
  total_before_dedup: number;
  duplicates_removed: number;
  stored_count: number;
  source_errors: Record<string, string>;
  papers: ResearchPaper[];
}

export interface DatasetRecord {
  id: number;
  research_id: number;
  original_filename: string;
  stored_filename: string;
  file_path: string;
  cleaned_file_path: string | null;
  file_size_bytes: number;
  row_count: number;
  column_count: number;
  columns: string[] | null;
  column_types: Record<string, string> | null;
  missing_values: Record<string, number> | null;
  duplicate_rows: number;
  created_at: string;
}

export interface DatasetPreviewResponse {
  dataset_id: number;
  research_id: number;
  original_filename: string;
  showing_cleaned: boolean;
  row_count: number;
  column_count: number;
  columns: string[];
  column_types: Record<string, string>;
  missing_values: Record<string, number>;
  missing_percentages: Record<string, number>;
  duplicate_rows: number;
  preview_rows: Array<Record<string, unknown>>;
}

export interface DatasetCleanPayload {
  missing_strategy: "none" | "drop_rows" | "mean" | "median" | "mode" | "constant";
  fill_value?: string | number | null;
  remove_duplicates: boolean;
  convert_types: boolean;
  normalize_columns?: string[];
  normalization_method?: "standard" | "minmax";
}

export interface DatasetCleanResponse {
  dataset_id: number;
  cleaned_file_path: string;
  record_id: number;
  cleaning_summary: {
    original_row_count: number;
    final_row_count: number;
    original_column_count: number;
    final_column_count: number;
    missing_values_detected: Record<string, number>;
    missing_values_percentages: Record<string, number>;
    missing_values_handled: number;
    missing_values_remaining: Record<string, number>;
    duplicate_rows_detected: number;
    duplicate_rows_removed: number;
    transformations_performed: string[];
    warnings_and_limitations: string[];
    column_types_after_cleaning: Record<string, string>;
    cleaned_filename: string;
    original_preserved: boolean;
  };
}

export interface WorkflowRunResponse {
  id: number;
  research_id: number;
  status: string;
  execution_mode: string;
  provider_used: string | null;
  quality_status: string | null;
  revision_count: number;
  max_revisions: number;
  errors: string[];
  started_at: string;
  completed_at: string | null;
}

export interface AgentExecutionRecord {
  id: number;
  workflow_run_id: number;
  research_id: number;
  agent_name: string;
  status: string;
  execution_mode: string;
  provider_used: string | null;
  summary: string | null;
  output: Record<string, unknown> | null;
  error_message: string | null;
  execution_time: number;
  revision_count: number;
  executed_at: string;
}

export interface WorkflowDetailResponse {
  workflow: WorkflowRunResponse | null;
  agent_status: Record<string, string>;
  llm_provider_status: LLMProviderStatus;
  quality_status: string | null;
  final_report_content: string | null;
  report_metadata: {
    report_type?: string;
    sections?: string[];
    incomplete_sections?: string[];
    quality_status?: string;
    execution_mode?: string;
    revision_count?: number;
    hypothesis_source?: string;
    hypothesis_generated_by_ai?: boolean;
  };
}

export interface ResearcherHypothesisUpsertPayload {
  research_hypothesis: string;
  null_hypothesis: string;
  alternative_hypothesis: string;
  independent_variables: string[];
  dependent_variable: string;
  statistical_method: "OLS regression" | "Pearson correlation" | "Spearman correlation";
  rationale: string;
  researcher_confirmed: boolean;
}

export interface ResearcherHypothesisResponse {
  id: number;
  research_id: number;
  research_hypothesis: string;
  null_hypothesis: string;
  alternative_hypothesis: string;
  independent_variables: string[];
  dependent_variable: string;
  statistical_method: string;
  rationale: string;
  source: string;
  generated_by_ai: boolean;
  researcher_confirmed: boolean;
  confirmed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AgentLogItem {
  timestamp: string;
  agent_name: string;
  status: string;
  message: string;
  execution_mode: string;
  execution_time: number;
  revision_count: number;
}

export interface AgentLogsResponse {
  research_id: number;
  workflow_run_id: number | null;
  execution_mode: string | null;
  logs: AgentLogItem[];
  errors: string[];
}

export interface WorkflowStreamPayload {
  has_run: boolean;
  workflow_run_id: number | null;
  status: string;
  execution_mode: string;
  provider_used?: string | null;
  quality_status: string | null;
  revision_count: number;
  max_revisions?: number;
  agent_status: Record<string, string>;
  execution_logs: AgentLogItem[];
  errors: string[];
  has_report: boolean;
}

export interface DescriptiveStatColumn {
  count: number;
  missing_count: number;
  mean: number | null;
  median: number | null;
  mode: number | null;
  min: number | null;
  max: number | null;
  range: number | null;
  variance: number | null;
  std_dev: number | null;
  q1: number | null;
  q3: number | null;
  iqr: number | null;
}

export interface DescriptiveStatsResult {
  analysis_type: string;
  columns_analyzed: string[];
  summary: Record<string, DescriptiveStatColumn>;
  warnings: string[];
}

export interface CorrelationPairwise {
  variable_x: string;
  variable_y: string;
  n: number;
  coefficient: number | null;
  p_value: number | null;
  strength: string;
  interpretation: string;
}

export interface CorrelationStatsResult {
  analysis_type: string;
  method: string;
  significance_level: number;
  columns: string[];
  correlation_matrix: Record<string, Record<string, number | null>>;
  p_value_matrix: Record<string, Record<string, number | null>>;
  pairwise_results: CorrelationPairwise[];
  causation_disclaimer: string;
  warnings: string[];
}

export interface OLSRegressionResult {
  analysis_type: string;
  dependent_variable: string;
  independent_variables: string[];
  sample_size: number;
  missing_rows_dropped: number;
  significance_level: number;
  coefficients: Record<string, number | null>;
  std_errors: Record<string, number | null>;
  t_values: Record<string, number | null>;
  p_values: Record<string, number | null>;
  confidence_intervals: Record<string, [number | null, number | null]>;
  robust_hc3?: {
    covariance_type: string;
    applied_reason: string;
    std_errors: Record<string, number | null>;
    t_values: Record<string, number | null>;
    p_values: Record<string, number | null>;
    confidence_intervals: Record<string, [number | null, number | null]>;
    f_statistic: number | null;
    f_pvalue: number | null;
  } | null;
  r_squared: number | null;
  adjusted_r_squared: number | null;
  f_statistic: number | null;
  f_pvalue: number | null;
  residual_diagnostics: {
    residual_mean: number | null;
    residual_std: number | null;
    skewness: number | null;
    kurtosis: number | null;
    jarque_bera_stat: number | null;
    jarque_bera_pvalue: number | null;
    durbin_watson: number | null;
    breusch_pagan_stat: number | null;
    breusch_pagan_pvalue: number | null;
    condition_number: number | null;
  };
  summary_text: string;
  model_warnings: string[];
  validity_disclaimer: string;
}

export interface ExperimentalResultRecord {
  id: number;
  research_id: number;
  dataset_id: number | null;
  analysis_type: string;
  results: Record<string, unknown>;
  created_at: string;
}

export interface VisualizationRecord {
  id: number;
  research_id: number;
  dataset_id: number | null;
  chart_type: string;
  title: string;
  chart_data: {
    data: Array<Record<string, unknown>>;
    layout: Record<string, unknown>;
  };
  created_at: string;
}

export interface RoadmapModule {
  slug: string;
  title: string;
  phase: string;
  summary: string;
  plannedAgents: string[];
  deliverables: string[];
}
