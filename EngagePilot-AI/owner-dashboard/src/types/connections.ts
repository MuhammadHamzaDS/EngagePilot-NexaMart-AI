export type ConnectorType =
  | "oauth"
  | "api"
  | "native"
  | "plugin";

export type ConnectionStatus =
  | "pending"
  | "connected"
  | "error"
  | "disabled";

export type CredentialType =
  | "api_token"
  | "oauth2"
  | "basic_auth"
  | "custom";

export type ExecutionMode =
  | "disabled"
  | "direct"
  | "customer_confirmation"
  | "owner_approval";

export interface ConnectorDefinition {
  id: string;
  key: string;
  name: string;
  description: string | null;
  connector_type: ConnectorType;
  version: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ConnectorDefinitionListResponse {
  items: ConnectorDefinition[];
  total: number;
  limit: number;
  offset: number;
}

export interface ConnectedSystem {
  id: string;
  organization_id: string;
  connector_definition_id: string;
  name: string;
  external_identifier: string | null;
  base_url: string | null;
  status: ConnectionStatus;
  settings: Record<string, unknown>;
  last_synced_at: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ConnectedSystemListResponse {
  items: ConnectedSystem[];
  total: number;
  limit: number;
  offset: number;
}

export interface ConnectedSystemCreate {
  connector_definition_id: string;
  name: string;
  external_identifier: string | null;
  base_url: string | null;
  settings: Record<string, unknown>;
}

export interface ConnectedSystemUpdate {
  name?: string;
  external_identifier?: string | null;
  base_url?: string | null;
  settings?: Record<string, unknown>;
  is_active?: boolean;
}

export interface ConnectionCredential {
  id: string;
  connected_system_id: string;
  credential_type: CredentialType;
  credential_keys: string[];
  expires_at: string | null;
  last_rotated_at: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ConnectionCredentialUpsert {
  credential_type: CredentialType;
  credentials: Record<string, string>;
  expires_at: string | null;
}

export interface ConnectionVerification {
  connection_id: string;
  connector_definition_id: string;
  connector_key: string;
  verification_status: "verified" | "failed";
  connection_status: "connected" | "error";
  external_identifier: string | null;
  display_name: string | null;
  message: string;
  metadata?: Record<string, unknown>;
  verified_at: string;
}

export interface CapabilityPolicySummary {
  id: string;
  key: string;
  name: string;
  description: string | null;
  module_key: string;
  action_type: string;
  risk_level: string;
  default_execution_mode: string;
  is_active: boolean;
}

export interface ConnectionCapabilityPolicy {
  id: string;
  connected_system_id: string;
  capability_definition_id: string;
  is_enabled: boolean;
  execution_mode: ExecutionMode;
  settings: Record<string, unknown>;
  capability_definition: CapabilityPolicySummary;
  created_at: string;
  updated_at: string;
}

export interface ConnectionCapabilityPolicyListResponse {
  items: ConnectionCapabilityPolicy[];
  total: number;
  limit: number;
  offset: number;
}

export interface ConnectionCapabilityPolicyUpdate {
  is_enabled?: boolean | null;
  execution_mode?: ExecutionMode | null;
  settings?: Record<string, unknown> | null;
}

export interface ConnectionCapabilitySyncResponse {
  connection_id: string;
  total_supported_capabilities: number;
  created_policies: number;
}

export interface ShopifyOAuthAuthorizeRequest {
  organization_id: string;
  shop_domain: string;
}

export interface ShopifyOAuthAuthorizeResponse {
  authorization_url: string;
  launch_url: string;
  shop_domain: string;
  expires_at: string;
}
