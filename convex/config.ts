export function getAIServiceUrl(): string {
  const configuredUrl = process.env.AI_SERVICE_URL?.trim();
  if (!configuredUrl) {
    throw new Error("AI_SERVICE_URL is not configured");
  }
  return configuredUrl.replace(/\/$/, "");
}
