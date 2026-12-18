import axios from "axios";

import { api } from "../lib/api";
import type {
  ConnectedSystem,
  ConnectedSystemCreate,
  ConnectedSystemListResponse,
  ConnectedSystemUpdate,
  ConnectionCapabilityPolicy,
  ConnectionCapabilityPolicyListResponse,
  ConnectionCapabilityPolicyUpdate,
  ConnectionCapabilitySyncResponse,
  ConnectionCredential,
  ConnectionCredentialUpsert,
  ConnectionStatus,
  ConnectionVerification,
  ConnectorDefinition,
  ConnectorDefinitionListResponse,
  ShopifyOAuthAuthorizeRequest,
  ShopifyOAuthAuthorizeResponse,
} from "../types/connections";

interface ConnectorDefinitionListParams {
  limit?: number;
  offset?: number;
  active_only?: boolean;
}

interface ConnectionListParams {
  limit?: number;
  offset?: number;
  active_only?: boolean;
  status?: ConnectionStatus;
  connector_definition_id?: string;
}

export const connectionService = {
  async listConnectorDefinitions(
    params: ConnectorDefinitionListParams = {},
  ): Promise<ConnectorDefinitionListResponse> {
    const response = await api.get<ConnectorDefinitionListResponse>(
      "/connector-definitions/",
      {
        params: {
          limit: params.limit ?? 100,
          offset: params.offset ?? 0,
          active_only: params.active_only ?? true,
        },
      },
    );

    return response.data;
  },

  async getConnectorDefinition(
    connectorDefinitionId: string,
  ): Promise<ConnectorDefinition> {
    const response = await api.get<ConnectorDefinition>(
      `/connector-definitions/${connectorDefinitionId}/`,
    );

    return response.data;
  },

  async listConnections(
    organizationId: string,
    params: ConnectionListParams = {},
  ): Promise<ConnectedSystemListResponse> {
    const response = await api.get<ConnectedSystemListResponse>(
      `/organizations/${organizationId}/connections/`,
      {
        params: {
          limit: params.limit ?? 100,
          offset: params.offset ?? 0,
          active_only: params.active_only ?? false,
          status: params.status,
          connector_definition_id: params.connector_definition_id,
        },
      },
    );

    return response.data;
  },

  async getConnection(connectionId: string): Promise<ConnectedSystem> {
    const response = await api.get<ConnectedSystem>(
      `/connections/${connectionId}/`,
    );

    return response.data;
  },

  async createConnection(
    organizationId: string,
    payload: ConnectedSystemCreate,
  ): Promise<ConnectedSystem> {
    const response = await api.post<ConnectedSystem>(
      `/organizations/${organizationId}/connections/`,
      payload,
    );

    return response.data;
  },

  async updateConnection(
    connectionId: string,
    payload: ConnectedSystemUpdate,
  ): Promise<ConnectedSystem> {
    const response = await api.patch<ConnectedSystem>(
      `/connections/${connectionId}/`,
      payload,
    );

    return response.data;
  },

  async disconnectConnection(connectionId: string): Promise<void> {
    await api.delete(`/connections/${connectionId}/`);
  },

  async getCredentialMetadata(
    connectionId: string,
  ): Promise<ConnectionCredential | null> {
    try {
      const response = await api.get<ConnectionCredential>(
        `/connections/${connectionId}/credentials/`,
      );

      return response.data;
    } catch (error) {
      if (
        axios.isAxiosError(error) &&
        error.response?.status === 404
      ) {
        return null;
      }

      throw error;
    }
  },

  async saveCredentials(
    connectionId: string,
    payload: ConnectionCredentialUpsert,
  ): Promise<ConnectionCredential> {
    const response = await api.put<ConnectionCredential>(
      `/connections/${connectionId}/credentials/`,
      payload,
    );

    return response.data;
  },

  async disableCredentials(connectionId: string): Promise<void> {
    await api.delete(`/connections/${connectionId}/credentials/`);
  },

  async verifyConnection(
    connectionId: string,
  ): Promise<ConnectionVerification> {
    const response = await api.post<ConnectionVerification>(
      `/connections/${connectionId}/verify/`,
    );

    return response.data;
  },

  async synchronizeCapabilities(
    connectionId: string,
  ): Promise<ConnectionCapabilitySyncResponse> {
    const response = await api.post<ConnectionCapabilitySyncResponse>(
      `/connections/${connectionId}/capabilities/sync/`,
    );

    return response.data;
  },

  async listCapabilityPolicies(
    connectionId: string,
  ): Promise<ConnectionCapabilityPolicyListResponse> {
    const response =
      await api.get<ConnectionCapabilityPolicyListResponse>(
        `/connections/${connectionId}/capabilities/`,
        {
          params: {
            limit: 100,
            offset: 0,
            enabled_only: false,
          },
        },
      );

    return response.data;
  },

  async updateCapabilityPolicy(
    connectionId: string,
    capabilityId: string,
    payload: ConnectionCapabilityPolicyUpdate,
  ): Promise<ConnectionCapabilityPolicy> {
    const response = await api.patch<ConnectionCapabilityPolicy>(
      `/connections/${connectionId}/capabilities/${capabilityId}/`,
      payload,
    );

    return response.data;
  },

  async startShopifyAuthorization(
    payload: ShopifyOAuthAuthorizeRequest,
  ): Promise<ShopifyOAuthAuthorizeResponse> {
    const response = await api.post<ShopifyOAuthAuthorizeResponse>(
      "/connectors/shopify/authorize/",
      payload,
      {
        withCredentials: true,
      },
    );

    return response.data;
  },
};
