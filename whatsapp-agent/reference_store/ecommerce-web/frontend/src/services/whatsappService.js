import apiClient from "../api/client";

const base = "/integrations/engagepilot/whatsapp";

export async function getWhatsAppLinkStatus() {
  const { data } = await apiClient.get(`${base}/status/`);
  return data;
}

export async function createWhatsAppLinkCode(notificationsOptIn) {
  const { data } = await apiClient.post(`${base}/link-code/`, {
    notifications_opt_in: notificationsOptIn === true,
  });
  return data;
}

export async function unlinkWhatsApp() {
  const { data } = await apiClient.post(`${base}/unlink/`);
  return data;
}
