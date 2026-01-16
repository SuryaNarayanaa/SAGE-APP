/**
 * Convex Client Provider for SAGE
 * Provides Convex client for real-time sync features
 * 
 * NOTE: Convex is OPTIONAL. The app works fully with just the AI Service backend.
 * Convex adds real-time sync, but all core features work without it.
 */

import { ConvexProvider, ConvexReactClient } from "convex/react";
import type { ReactNode } from "react";

// Get Convex URL from environment variable
const getConvexUrl = (): string | null => {
  const envUrl = import.meta.env.VITE_CONVEX_URL;
  
  // Valid Convex URL provided
  if (envUrl && 
      envUrl !== "https://placeholder-url.convex.cloud" &&
      envUrl.includes(".convex.cloud")) {
    return envUrl;
  }
  
  // No valid Convex URL - Convex features disabled
  console.info("VITE_CONVEX_URL not configured. Convex sync disabled - using AI Service API only.");
  return null;
};

const convexUrl = getConvexUrl();

// Only create client if URL is available
// Use a dummy URL if not configured - the provider is still needed but won't connect
const convex = new ConvexReactClient(
  convexUrl ?? "https://disabled.convex.cloud"
);

export function ConvexClientProvider({ children }: { children: ReactNode }) {
  // If Convex is not configured, still wrap children but client won't function
  return <ConvexProvider client={convex}>{children}</ConvexProvider>;
}

// Export for direct access - check if configured before using
export { convex };
export const isConvexConfigured = convexUrl !== null;
