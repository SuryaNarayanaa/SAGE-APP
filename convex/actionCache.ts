/**
 * Action Cache Configuration for SAGE
 * Caches expensive AI responses for faster repeated queries
 */

import { components } from "./_generated/api";
import { action } from "./_generated/server";
import { v } from "convex/values";

// ============================================================================
// ACTION CACHE INITIALIZATION
// ============================================================================

/**
 * Custom cache wrapper for the action-cache component
 * Provides a simple get/set/delete interface for generic data caching
 */
export const cache = {
  /**
   * Get a value from the cache
   */
  get: async (ctx: any, key: string) => {
    try {
      const result = await ctx.runQuery(components.actionCache.lib.get, {
        name: "default",
        args: { key },
        ttl: null,
      });
      return result.kind === "hit" ? result.value : null;
    } catch (error) {
      console.error("Cache get error:", error);
      return null;
    }
  },

  /**
   * Set a value in the cache
   */
  set: async (ctx: any, key: string, value: any, options?: { ttl?: number }) => {
    try {
      await ctx.runMutation(components.actionCache.lib.put, {
        name: "default",
        args: { key },
        value,
        ttl: options?.ttl ?? 60 * 60 * 1000, // Default 1 hour
      });
    } catch (error) {
      console.error("Cache set error:", error);
    }
  },

  /**
   * Delete a value from the cache
   */
  delete: async (ctx: any, key: string) => {
    try {
      await ctx.runMutation(components.actionCache.lib.remove, {
        name: "default",
        args: { key },
      });
    } catch (error) {
      console.error("Cache delete error:", error);
    }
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
        ...cached,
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
        ...cached,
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
        ...cached,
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

      // Cache for 1 hour (summaries don't change often)
      await cache.set(ctx, cacheKey, {
        summary: result.answer,
        documentId: args.documentId,
        generatedAt: Date.now(),
      }, {
        ttl: 60 * 60 * 1000,
      });

      return {
        summary: result.answer,
        documentId: args.documentId,
        generatedAt: Date.now(),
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
        ...cached,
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

      const entities = result.nodes?.filter((n: any) => n.type !== "Document" && n.type !== "Chunk") ?? [];

      // Cache for 2 hours
      await cache.set(ctx, cacheKey, {
        entities,
        documentId: args.documentId,
        extractedAt: Date.now(),
      }, {
        ttl: 2 * 60 * 60 * 1000,
      });

      return {
        entities,
        documentId: args.documentId,
        extractedAt: Date.now(),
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
        ...cached,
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

    // Note: Search caches would need to be invalidated based on content
    // For now, they'll expire naturally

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
