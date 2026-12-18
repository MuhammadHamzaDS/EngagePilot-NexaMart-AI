const normalizeBaseUrl = (value: string): string => value.replace(/\/$/, "");

export const env = {
  apiBaseUrl: normalizeBaseUrl(
    import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1",
  ),
  defaultOrganizationId:
    import.meta.env.VITE_DEFAULT_ORGANIZATION_ID ?? "",
} as const;
