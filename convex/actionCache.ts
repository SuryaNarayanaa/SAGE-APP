/**
 * Action Cache Configuration for SAGE
 * 
 * NOTE: This file is a placeholder for action cache integration.
 * The full caching functionality requires:
 * 1. Running `npx convex dev` to generate types
 * 2. Proper component registration in convex.config.ts
 * 
 * Currently uses a simple in-memory approach for illustration.
 */

import { action } from "./_generated/server";
import { v } from "convex/values";

// ============================================================================
// SIMPLE CACHE (In-memory for now - production would use component)
// ============================================================================

// In-memory cache for demonstration (will be replaced by component)
const memoryCache = new Map<string, { value: unknown; expiresAt: number }>();

/**
 * Simple cache implementation
 * In production, this would use the action-cache component
 */
const cache = {
  get: async (_ctx: unknown, key: string): Promise<unknown> => {
    const entry = memoryCache.get(key);
    if (!entry) return null;
    if (Date.now() > entry.expiresAt) {
      memoryCache.delete(key);
      return null;
    }
    return entry.value;
  },

  set: async (
    _ctx: unknown, 
    key: string, 
    value: unknown, 
    options?: { ttl?: number }
  ): Promise<void> => {
    const ttl = options?.ttl ?? 60 * 60 * 1000; // Default 1 hour
    memoryCache.set(key, {
      value,
      expiresAt: Date.now() + ttl,
    });
  },

  delete: async (_ctx: unknown, key: string): Promise<void> => {
    memoryCache.delete(key);
  },
};

// ============================================================================
// CACHED AI ACTIONS
// ============================================================================

const AI_SERVICE_URL = "http://localhost:8000";

/**
 * Cached document search - caches search results for repeated queries
 */
export const cachedDocumentSearch = action({
  args: {
    query: v.string(),
    searchType: v.optional(v.string()),
    topK: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    // Create cache key from args
    const cacheKey = `search:${args.query}:${args.searchType ?? "hybrid"}:${args.topK ?? 10}`;

    // Check cache first
    const cached = await cache.get(ctx, cacheKey);
    if (cached) {
      return {
        ...(cached as Record<string, unknown>),
        fromCache: true,
      };
    }

    // Make the actual API call
    try {
      const response = await fetch(`${AI_SERVICE_URL}/query/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: args.query,
          search_type: args.searchType ?? "hybrid",
          top_k: args.topK ?? 10,
        }),
      });

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();

      // Cache the result for 30 minutes
      await cache.set(ctx, cacheKey, result, {
        ttl: 30 * 60 * 1000,
      });

      return {
        ...result,
        fromCache: false,
      };
    } catch (error) {
      throw error;
    }
  },
});

/**
 * Cached graph stats - caches graph statistics
 */
export const cachedGraphStats = action({
  args: {},
  handler: async (ctx) => {
    const cacheKey = "graph:stats";

    // Check cache first
    const cached = await cache.get(ctx, cacheKey);
    if (cached) {
      return {
        ...(cached as Record<string, unknown>),
        fromCache: true,
      };
    }

    try {
      const response = await fetch(`${AI_SERVICE_URL}/graph/stats`);

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();

      // Cache for 5 minutes
      await cache.set(ctx, cacheKey, result, {
        ttl: 5 * 60 * 1000,
      });

      return {
        ...result,
        fromCache: false,
      };
    } catch (error) {
      throw error;
    }
  },
});

/**
 * Cached document summary - caches document summaries
 */
export const cachedDocumentSummary = action({
  args: {
    documentId: v.string(),
  },
  handler: async (ctx, args) => {
    const cacheKey = `summary:${args.documentId}`;

    // Check cache first
    const cached = await cache.get(ctx, cacheKey);
    if (cached) {
      return {
        ...(cached as Record<string, unknown>),
        fromCache: true,
      };
    }

    try {
      // Generate summary via AI service
      const response = await fetch(`${AI_SERVICE_URL}/query/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: "Provide a comprehensive summary of this document, including key points, main themes, and important details.",
          document_ids: [args.documentId],
          use_web_search: false,
          max_contexts: 20,
        }),
      });

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();

      const cacheValue = {
        summary: result.answer,
        documentId: args.documentId,
        generatedAt: Date.now(),
      };

      // Cache for 1 hour (summaries don't change often)
      await cache.set(ctx, cacheKey, cacheValue, {
        ttl: 60 * 60 * 1000,
      });

      return {
        ...cacheValue,
        fromCache: false,
      };
    } catch (error) {
      throw error;
    }
  },
});

/**
 * Cached entity extraction results
 */
export const cachedEntityExtraction = action({
  args: {
    documentId: v.string(),
  },
  handler: async (ctx, args) => {
    const cacheKey = `entities:${args.documentId}`;

    // Check cache first
    const cached = await cache.get(ctx, cacheKey);
    if (cached) {
      return {
        ...(cached as Record<string, unknown>),
        fromCache: true,
      };
    }

    try {
      const response = await fetch(
        `${AI_SERVICE_URL}/graph/document/${args.documentId}?include_entities=true`
      );

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();

      const entities = result.nodes?.filter(
        (n: Record<string, unknown>) => n.type !== "Document" && n.type !== "Chunk"
      ) ?? [];

      const cacheValue = {
        entities,
        documentId: args.documentId,
        extractedAt: Date.now(),
      };

      // Cache for 2 hours
      await cache.set(ctx, cacheKey, cacheValue, {
        ttl: 2 * 60 * 60 * 1000,
      });

      return {
        ...cacheValue,
        fromCache: false,
      };
    } catch (error) {
      throw error;
    }
  },
});

/**
 * Cached workspace stats
 */
export const cachedWorkspaceStats = action({
  args: {},
  handler: async (ctx) => {
    const cacheKey = "workspace:stats";

    // Check cache first
    const cached = await cache.get(ctx, cacheKey);
    if (cached) {
      return {
        ...(cached as Record<string, unknown>),
        fromCache: true,
      };
    }

    try {
      const response = await fetch(`${AI_SERVICE_URL}/workspace/stats`);

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();

      // Cache for 2 minutes
      await cache.set(ctx, cacheKey, result, {
        ttl: 2 * 60 * 1000,
      });

      return {
        ...result,
        fromCache: false,
      };
    } catch (error) {
      throw error;
    }
  },
});

// ============================================================================
// CACHE MANAGEMENT
// ============================================================================

/**
 * Invalidate cache for a specific document (call after document update)
 */
export const invalidateDocumentCache = action({
  args: {
    documentId: v.string(),
  },
  handler: async (ctx, args) => {
    // Invalidate all caches related to this document
    await cache.delete(ctx, `summary:${args.documentId}`);
    await cache.delete(ctx, `entities:${args.documentId}`);

    return { success: true };
  },
});

/**
 * Invalidate all workspace-level caches
 */
export const invalidateWorkspaceCaches = action({
  args: {},
  handler: async (ctx) => {
    await cache.delete(ctx, "graph:stats");
    await cache.delete(ctx, "workspace:stats");

    return { success: true };
  },
});

// ============================================================================
// FUTURE: Full Action Cache Integration
// ============================================================================
// 
// When @convex-dev/action-cache is properly configured:
//
// import { ActionCache } from "@convex-dev/action-cache";
// import { components } from "./_generated/api";
//
// export const actionCache = new ActionCache(components.actionCache);
//
// export const cachedSearch = actionCache.create({
//   name: "documentSearch",
//   ttl: 30 * 60 * 1000, // 30 minutes
//   action: async (ctx, args) => { ... },
// });
