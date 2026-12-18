import { api } from "../lib/api";
import type {
  KnowledgeChunk,
  KnowledgeCreate,
  KnowledgeDocument,
  KnowledgeQueuedResponse,
  KnowledgeStatus,
  KnowledgeUpdate,
} from "../types/knowledge";

interface KnowledgeListParams {
  connected_system_id?: string;
  status?: KnowledgeStatus;
  include_archived?: boolean;
  offset?: number;
  limit?: number;
}

interface KnowledgeUploadPayload {
  file: File;
  connectedSystemId?: string | null;
  title?: string;
  languageCode?: string;
  metadata?: Record<string, unknown>;
}

export const knowledgeService = {
  async listDocuments(
    organizationId: string,
    params: KnowledgeListParams = {},
  ): Promise<KnowledgeDocument[]> {
    const response = await api.get<KnowledgeDocument[]>(
      `/organizations/${organizationId}/knowledge/documents/`,
      {
        params: {
          connected_system_id: params.connected_system_id,
          status: params.status,
          include_archived: params.include_archived ?? false,
          offset: params.offset ?? 0,
          limit: params.limit ?? 100,
        },
      },
    );

    return response.data;
  },

  async getDocument(documentId: string): Promise<KnowledgeDocument> {
    const response = await api.get<KnowledgeDocument>(
      `/knowledge/documents/${documentId}/`,
    );

    return response.data;
  },

  async createDocument(
    organizationId: string,
    payload: KnowledgeCreate,
  ): Promise<KnowledgeQueuedResponse> {
    const response = await api.post<KnowledgeQueuedResponse>(
      `/organizations/${organizationId}/knowledge/documents/`,
      payload,
    );

    return response.data;
  },

  async uploadDocument(
    organizationId: string,
    payload: KnowledgeUploadPayload,
  ): Promise<KnowledgeQueuedResponse> {
    const form = new FormData();
    form.append("file", payload.file);

    if (payload.connectedSystemId) {
      form.append("connected_system_id", payload.connectedSystemId);
    }

    if (payload.title?.trim()) {
      form.append("title", payload.title.trim());
    }

    form.append("language_code", payload.languageCode?.trim() || "auto");

    if (payload.metadata && Object.keys(payload.metadata).length > 0) {
      form.append("document_metadata_json", JSON.stringify(payload.metadata));
    }

    const response = await api.post<KnowledgeQueuedResponse>(
      `/organizations/${organizationId}/knowledge/documents/upload/`,
      form,
      {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      },
    );

    return response.data;
  },

  async updateDocument(
    documentId: string,
    payload: KnowledgeUpdate,
  ): Promise<KnowledgeDocument> {
    const response = await api.patch<KnowledgeDocument>(
      `/knowledge/documents/${documentId}/`,
      payload,
    );

    return response.data;
  },

  async processDocument(documentId: string): Promise<KnowledgeQueuedResponse> {
    const response = await api.post<KnowledgeQueuedResponse>(
      `/knowledge/documents/${documentId}/process/`,
    );

    return response.data;
  },

  async archiveDocument(documentId: string): Promise<void> {
    await api.delete(`/knowledge/documents/${documentId}/`);
  },

  async listChunks(
    documentId: string,
    params: { offset?: number; limit?: number } = {},
  ): Promise<KnowledgeChunk[]> {
    const response = await api.get<KnowledgeChunk[]>(
      `/knowledge/documents/${documentId}/chunks/`,
      {
        params: {
          offset: params.offset ?? 0,
          limit: params.limit ?? 100,
        },
      },
    );

    return response.data;
  },
};
