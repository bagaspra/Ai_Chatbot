/**
 * Shared TypeScript interfaces matching backend/app/api/schemas.py SSE & REST contracts.
 */

export interface SQLTracePayload {
  purpose: string;
  sql: string;
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
  truncated?: boolean;
  execution_ms: number;
  ok?: boolean;
  error?: string | null;
}

export interface CitationItem {
  source_file: string;
  section_title: string;
  page_or_part: string;
  score: number;
  excerpt: string;
}

export interface DocCitationPayload {
  query: string;
  citations: CitationItem[];
}

export interface ChartSeriesItem {
  key: string;
  label: string;
}

export type ChartKind = "bar" | "line" | "pie";

export interface ChartPayload {
  chart_type: ChartKind;
  title: string;
  x_key: string;
  series: ChartSeriesItem[];
  data: Record<string, unknown>[];
}

export interface AssistantErrorState {
  code: string;
  message: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  status?: "streaming" | "done" | "error";
  activeStep?: string | null;
  steps: string[];
  sqlTraces: SQLTracePayload[];
  docCitations: DocCitationPayload[];
  charts: ChartPayload[];
  turnMs?: number | null;
  error?: AssistantErrorState | null;
}

export interface SseFrame {
  event: string;
  data: Record<string, unknown>;
}

export interface ThreadSummaryItem {
  thread_id: string;
  title: string;
  message_count: number;
}

export interface ThreadListResponse {
  threads: ThreadSummaryItem[];
}

export interface ThreadMessageItem {
  role: "user" | "assistant";
  content: string;
  sql_traces: SQLTracePayload[];
  doc_citations: DocCitationPayload[];
  charts: ChartPayload[];
}

export interface ThreadHistoryResponse {
  thread_id: string;
  messages: ThreadMessageItem[];
}

export type LlmProvider = "deepseek" | "openrouter";

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  llm_provider: string;
  llm_model: string;
  llm_configured: boolean;
  openrouter_configured?: boolean;
  openrouter_models?: string[];
  storage: {
    data_dir: string;
    duckdb_path: string;
    duckdb_initialized: boolean;
    qdrant_path: string;
    qdrant_initialized: boolean;
  };
}

export interface TableColumnItem {
  name: string;
  data_type: string;
}

export interface TableSourceItem {
  table_name: string;
  row_count: number;
  columns: TableColumnItem[];
  date_bounds: Record<string, { min: string; max: string }>;
  enum_values: Record<string, string[]>;
  sample_rows: Record<string, unknown>[];
}

export interface DocumentSourceItem {
  source_file: string;
  file_type: string;
  chunk_count: number;
  sections: string[];
}

export interface SourcesListResponse {
  tables: TableSourceItem[];
  documents: DocumentSourceItem[];
}

export interface UploadSourceResponse {
  status: "ingested";
  source_type: "structured" | "document";
  filename: string;
  ingested_tables: Record<string, number>;
  chunk_count: number;
}
