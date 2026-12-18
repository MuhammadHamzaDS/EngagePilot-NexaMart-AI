export type KnowledgeSourceType =
  | "manual_text"
  | "faq"
  | "uploaded_file"
  | "connector_import"
  | "url";

export type KnowledgeStatus =
  | "pending"
  | "processing"
  | "ready"
  | "failed"
  | "archived";

export interface KnowledgeDocument {
  id: string;
  organization_id: string;
  connected_system_id: string | null;
  title: string;
  source_type: KnowledgeSourceType;
  status: KnowledgeStatus;
  content_type: string;
  original_filename: string | null;
  source_uri: string | null;
  language_code: string;
  checksum: string | null;
  chunk_count: number;
  version: number;
  is_active: boolean;
  processing_error: string | null;
  document_metadata: Record<string, unknown>;
  processed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeChunk {
  id: string;
  organization_id: string;
  connected_system_id: string | null;
  document_id: string;
  chunk_index: number;
  content: string;
  character_count: number;
  token_count: number | null;
  section_title: string | null;
  content_checksum: string;
  embedding_provider: string | null;
  embedding_model: string | null;
  embedded_at: string | null;
  chunk_metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeQueuedResponse {
  task_id: string;
  queue: string;
  status: "queued";
  document: KnowledgeDocument;
}

export interface ManualKnowledgeCreate {
  connected_system_id: string | null;
  title: string;
  source_type: "manual_text";
  content: string;
  language_code: string;
  document_metadata?: Record<string, unknown>;
}

export interface FaqKnowledgeCreate {
  connected_system_id: string | null;
  title: string;
  source_type: "faq";
  question: string;
  answer: string;
  language_code: string;
  document_metadata?: Record<string, unknown>;
}

export type KnowledgeCreate = ManualKnowledgeCreate | FaqKnowledgeCreate;

export interface KnowledgeUpdate {
  title?: string | null;
  language_code?: string | null;
  document_metadata?: Record<string, unknown> | null;
}
