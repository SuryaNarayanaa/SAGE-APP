const DEFAULT_AI_SERVICE_URL = "http://127.0.0.1:8000";

export function getAIServiceUrl(): string {
  const configuredUrl = import.meta.env.VITE_AI_SERVICE_URL?.trim();
  if (configuredUrl) {
    return configuredUrl.replace(/\/$/, "");
  }
  return DEFAULT_AI_SERVICE_URL;
}
