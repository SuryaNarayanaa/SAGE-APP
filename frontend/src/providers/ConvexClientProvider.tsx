/**
 * Convex Client Provider for SAGE
 * Provides Convex client with built-in authentication support
 * 
 * Uses @convex-dev/auth for authentication
 */

import { ConvexAuthProvider } from "@convex-dev/auth/react";
import { ConvexReactClient } from "convex/react";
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
  // Use ConvexAuthProvider which includes authentication support
  return <ConvexAuthProvider client={convex}>{children}</ConvexAuthProvider>;
}

// Export for direct access - check if configured before using
export { convex };
export const isConvexConfigured = convexUrl !== null;
