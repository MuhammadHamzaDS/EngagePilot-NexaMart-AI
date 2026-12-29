/**
 * Load the standalone EngagePilot SDK only when this store has a real
 * connected-system ID. Never bundle connector secrets in browser code.
 * The script itself is a distributable from EngagePilot/customer-widget.
 */
const connectionId = import.meta.env.VITE_ENGAGEPILOT_CONNECTION_ID?.trim();
if (connectionId) {
  const agentUrl = (import.meta.env.VITE_ENGAGEPILOT_AGENT_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
  const storeUrl = (import.meta.env.VITE_ENGAGEPILOT_STORE_URL || 'http://127.0.0.1:8001').replace(/\/$/, '');
  const widgetScript = document.createElement('script');
  widgetScript.src = '/zp-royal/engagepilot-widget.js';
  widgetScript.dataset.engagepilot = '';
  widgetScript.dataset.connectionId = connectionId;
  widgetScript.dataset.bridgeUrl = `${agentUrl}/api/v1/widget`;
  widgetScript.dataset.identityBridgeUrl = `${storeUrl}/api/integrations/engagepilot/widget/customer-session/`;
  widgetScript.dataset.authTokenStorageKey = 'access_token';
  widgetScript.dataset.refreshTokenStorageKey = 'refresh_token';
  widgetScript.dataset.authenticatedUserStorageKey = 'authenticated_user';
  widgetScript.dataset.authRefreshUrl = `${storeUrl}/api/account-security/token/refresh/`;
  widgetScript.dataset.excludePaths = '/login,/register,/forgot-password,/reset-password,/verify-email,/admin';
  widgetScript.dataset.position = 'bottom-right';
  widgetScript.dataset.debug = 'false';
  widgetScript.dataset.demo = 'false';
  document.head.append(widgetScript);
} else if (import.meta.env.DEV) {
  console.info('EngagePilot widget not loaded: run the NexaMart setup script to configure VITE_ENGAGEPILOT_CONNECTION_ID.');
}
