export interface Organization {
  id: string;
  name: string;
  slug: string;
  plan: "free" | "pro" | "enterprise";
}

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  role: "owner" | "admin" | "member";
  organization_id: string;
  organization_name: string;
}

export interface KnowledgeBase {
  id: string;
  name: string;
  description: string | null;
  doc_count: number;
  total_chunks: number;
  is_active: boolean;
  created_at: string;
}

export interface Document {
  id: string;
  filename: string;
  original_filename: string;
  file_size: number;
  mime_type: string;
  status: "pending" | "processing" | "completed" | "failed";
  chunk_count: number | null;
  error_message: string | null;
  created_at: string;
}

export interface DocumentStatus {
  id: string;
  status: Document["status"];
  chunk_count: number | null;
  error_message: string | null;
  logs: { stage: string; message: string | null; created_at: string }[];
}

export interface QuerySource {
  doc_id: string;
  filename: string;
  page: number;
  score: number;
}

export interface QueryHistoryItem {
  id: string;
  query: string;
  answer: string | null;
  sources: QuerySource[] | null;
  llm_model: string | null;
  tokens_used: number | null;
  latency_ms: number | null;
  created_at: string;
}

export interface TenantInfo {
  org_id: string;
  org_name: string;
  plan: string;
  status: "ACTIVE" | "INACTIVE" | "OFFLOADED" | "UNKNOWN";
}
