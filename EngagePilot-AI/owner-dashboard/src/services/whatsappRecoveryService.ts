import { api } from "../lib/api";

export interface WhatsAppRecoveryItem {
  message_id: string;
  status: "stuck" | "failed";
  attempts: number;
  created_at: string | null;
}

export interface WhatsAppRecoveryReport {
  connection_id: string;
  stuck_count: number;
  failed_count: number;
  items: WhatsAppRecoveryItem[];
}

export const whatsappRecoveryService = {
  async getReport(
    connectionId: string,
  ): Promise<WhatsAppRecoveryReport> {
    const response = await api.get<WhatsAppRecoveryReport>(
      `/connections/${encodeURIComponent(connectionId)}/whatsapp/recovery`,
      {
        params: {
          stuck_after_minutes: 5,
          limit: 100,
        },
      },
    );

    return response.data;
  },
};
