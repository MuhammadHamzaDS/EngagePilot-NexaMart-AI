export type ConversationChannel = "widget" | "dashboard" | "api";
export type ConversationStatus = "active" | "closed" | "archived";
export type MessageSenderType =
  | "customer"
  | "assistant"
  | "owner"
  | "system"
  | "tool";
export type MessageType =
  | "text"
  | "action_request"
  | "action_result"
  | "confirmation_request"
  | "approval_request"
  | "error";

export interface Conversation {
  id: string;
  organization_id: string;
  connected_system_id: string;
  external_customer_id: string | null;
  title: string | null;
  channel: ConversationChannel;
  status: ConversationStatus;
  preferred_language: string;
  conversation_metadata: Record<string, unknown>;
  last_message_at: string;
  created_at: string;
  updated_at: string;
}


export interface ConversationCreate {
  organization_id: string;
  connected_system_id: string;
  external_customer_id?: string | null;
  title?: string | null;
  channel?: ConversationChannel;
  preferred_language?: string;
  conversation_metadata?: Record<string, unknown>;
}

export interface ConversationMessage {
  id: string;
  conversation_id: string;
  sender_type: MessageSenderType;
  message_type: MessageType;
  content: string;
  language_code: string | null;
  normalized_text: string | null;
  message_metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface AgentRun {
  id: string;
  organization_id: string;
  connected_system_id: string;
  conversation_id: string;
  source_message_id: string;
  response_message_id: string | null;
  capability_execution_id: string | null;
  status: "routing" | "routed" | "failed";
  processing_status:
    | "not_started"
    | "processing"
    | "awaiting_tool"
    | "awaiting_customer_confirmation"
    | "awaiting_owner_approval"
    | "awaiting_rag"
    | "awaiting_rag_and_tool"
    | "blocked"
    | "completed"
    | "failed";
  route: string | null;
  workflow_status: string | null;
  capability_key: string | null;
  arguments: Record<string, unknown>;
  normalized_user_request: string | null;
  detected_language: string | null;
  response_language: string | null;
  clarification_question: string | null;
  confidence: number | null;
  decision_note: string | null;
  error_message: string | null;
  processing_error_message: string | null;
  run_metadata: Record<string, unknown>;
  started_at: string;
  completed_at: string | null;
  processing_started_at: string | null;
  processed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationChatRequest {
  sender_type: "owner";
  content: string;
  language_code?: string | null;
  message_metadata?: Record<string, unknown>;
}

export interface ConversationChatResponse {
  conversation_id: string;
  processing_status: AgentRun["processing_status"];
  is_terminal: boolean;
  requires_customer_confirmation: boolean;
  requires_owner_approval: boolean;
  user_message: ConversationMessage;
  assistant_message: ConversationMessage | null;
  agent_run: AgentRun;
}

export interface ConversationUpdate {
  title?: string | null;
  status?: ConversationStatus | null;
  preferred_language?: string | null;
  conversation_metadata?: Record<string, unknown> | null;
}
