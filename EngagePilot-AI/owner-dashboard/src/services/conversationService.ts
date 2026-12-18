import { api } from "../lib/api";
import type {
  Conversation,
  ConversationCreate,
  ConversationChatRequest,
  ConversationChatResponse,
  ConversationMessage,
  ConversationStatus,
  ConversationUpdate,
} from "../types/conversations";

interface ConversationListParams {
  status?: ConversationStatus;
  offset?: number;
  limit?: number;
}

export const conversationService = {
  async createOwnerConversation(
    payload: ConversationCreate,
  ): Promise<Conversation> {
    const response = await api.post<Conversation>(
      "/conversations/",
      payload,
    );

    return response.data;
  },

  async listOrganizationConversations(
    organizationId: string,
    params: ConversationListParams = {},
  ): Promise<Conversation[]> {
    const response = await api.get<Conversation[]>(
      `/organizations/${organizationId}/conversations/`,
      {
        params: {
          status: params.status,
          offset: params.offset ?? 0,
          limit: params.limit ?? 100,
        },
      },
    );

    return response.data;
  },

  async getConversation(conversationId: string): Promise<Conversation> {
    const response = await api.get<Conversation>(
      `/conversations/${conversationId}/`,
    );

    return response.data;
  },

  async updateConversation(
    conversationId: string,
    payload: ConversationUpdate,
  ): Promise<Conversation> {
    const response = await api.patch<Conversation>(
      `/conversations/${conversationId}/`,
      payload,
    );

    return response.data;
  },

  async listMessages(
    conversationId: string,
    params: { offset?: number; limit?: number } = {},
  ): Promise<ConversationMessage[]> {
    const response = await api.get<ConversationMessage[]>(
      `/conversations/${conversationId}/messages/`,
      {
        params: {
          offset: params.offset ?? 0,
          limit: params.limit ?? 200,
        },
      },
    );

    return response.data;
  },

  async sendOwnerChat(
    conversationId: string,
    content: string,
  ): Promise<ConversationChatResponse> {
    const payload: ConversationChatRequest = {
      sender_type: "owner",
      content,
      language_code: "en",
      message_metadata: {
        submitted_via: "owner_dashboard",
      },
    };

    const response = await api.post<ConversationChatResponse>(
      `/conversations/${conversationId}/chat/`,
      payload,
    );

    return response.data;
  },
};
