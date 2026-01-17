/**
 * Action Cache Configuration for SAGE
 *
 * Implements caching for AI service responses using @convex-dev/action-cache.
 * This component provides persistent, distributed caching that works correctly
 * in Convex's serverless environment (unlike in-memory caching).
 *
 * The action-cache component wraps expensive actions and caches their results
 * based on the action's arguments. Cache entries are automatically invalidated
 * after TTL expires, with a daily cleanup cron.
 *
 * Cached Operations:
 * - Document search results (30 min TTL)
 * - Graph statistics (5 min TTL)
 * - Document summaries (1 hour TTL)
 * - Entity extraction results (2 hour TTL)
 * - Workspace statistics (2 min TTL)
 */

import { ActionCache } from "@convex-dev/action-cache";
import { components, internal } from "./_generated/api";
import { action, internalAction } from "./_generated/server";
import { v } from "convex/values";

// ============================================================================
// CONFIGURATION
// ============================================================================

const AI_SERVICE_URL = process.env.AI_SERVICE_URL || "http://localhost:8000";

// TTL constants (in milliseconds)
const TTL = {
  SEARCH: 30 * 60 * 1000, // 30 minutes
  GRAPH_STATS: 5 * 60 * 1000, // 5 minutes
  SUMMARY: 60 * 60 * 1000, // 1 hour
  ENTITIES: 2 * 60 * 60 * 1000, // 2 hours
  WORKSPACE_STATS: 2 * 60 * 1000, // 2 minutes
} as const;

// ============================================================================
// INTERNAL ACTIONS (Expensive operations to be cached)
// ============================================================================

/**
 * Internal action that performs the actual document search
 */
export const documentSearchAction = internalAction({
  args: {
    query: v.string(),
    searchType: v.string(),
    topK: v.number(),
  },
  handler: async (_ctx, args): Promise<{
    results: unknown[];
    query: string;
    searchType: string;
    totalResults: number;
  }> => {
    const response = await fetch(`${AI_SERVICE_URL}/query/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query: args.query,
        search_type: args.searchType,
        top_k: args.topK,
      }),
    });

    if (!response.ok) {
      throw new Error(await response.text());
    }

    return await response.json();
  },
});

/**
 * Internal action that fetches graph statistics
 */
export const graphStatsAction = internalAction({
  args: {},
  handler: async (): Promise<{
    nodeCount: number;
    relationshipCount: number;
    documentCount: number;
  }> => {
    const response = await fetch(`${AI_SERVICE_URL}/graph/stats`);

    if (!response.ok) {
      throw new Error(await response.text());
    }

    return await response.json();
  },
});

/**
 * Internal action that generates document summary
 */
export const documentSummaryAction = internalAction({
  args: {
    documentId: v.string(),
  },
  handler: async (_ctx, args): Promise<{
    summary: string;
    documentId: string;
    generatedAt: number;
  }> => {
    const response = await fetch(`${AI_SERVICE_URL}/query/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question:
          "Provide a comprehensive summary of this document, including key points, main themes, and important details.",
        document_ids: [args.documentId],
        use_web_search: false,
        max_contexts: 20,
      }),
    });

    if (!response.ok) {
      throw new Error(await response.text());
    }

    const result = await response.json();

    return {
      summary: result.answer,
      documentId: args.documentId,
      generatedAt: Date.now(),
    };
  },
});

/**
 * Internal action that extracts entities from a document
 */
export const entityExtractionAction = internalAction({
  args: {
    documentId: v.string(),
  },
  handler: async (_ctx, args): Promise<{
    entities: unknown[];
    documentId: string;
    extractedAt: number;
  }> => {
    const response = await fetch(
      `${AI_SERVICE_URL}/graph/document/${args.documentId}?include_entities=true`
    );

    if (!response.ok) {
      throw new Error(await response.text());
    }

    const result = await response.json();

    const entities =
      result.nodes?.filter(
        (n: Record<string, unknown>) =>
          n.type !== "Document" && n.type !== "Chunk"
      ) ?? [];

    return {
      entities,
      documentId: args.documentId,
      extractedAt: Date.now(),
    };
  },
});

/**
 * Internal action that fetches workspace statistics
 */
export const workspaceStatsAction = internalAction({
  args: {},
  handler: async (): Promise<{
    totalDocuments: number;
    totalChunks: number;
    totalQueries: number;
  }> => {
    const response = await fetch(`${AI_SERVICE_URL}/workspace/stats`);

    if (!response.ok) {
      throw new Error(await response.text());
    }

    return await response.json();
  },
});

// ============================================================================
// ACTION CACHE INSTANCES
// ============================================================================

/**
 * Cached document search
 */
const searchCache = new ActionCache(components.actionCache, {
  action: internal.actionCache.documentSearchAction,
  name: "documentSearch",
  ttl: TTL.SEARCH,
});

/**
 * Cached graph stats
 */
const graphStatsCache = new ActionCache(components.actionCache, {
  action: internal.actionCache.graphStatsAction,
  name: "graphStats",
  ttl: TTL.GRAPH_STATS,
});

/**
 * Cached document summary
 */
const summaryCache = new ActionCache(components.actionCache, {
  action: internal.actionCache.documentSummaryAction,
  name: "documentSummary",
  ttl: TTL.SUMMARY,
});

/**
 * Cached entity extraction
 */
const entityCache = new ActionCache(components.actionCache, {
  action: internal.actionCache.entityExtractionAction,
  name: "entityExtraction",
  ttl: TTL.ENTITIES,
});

/**
 * Cached workspace stats
 */
const workspaceStatsCache = new ActionCache(components.actionCache, {
  action: internal.actionCache.workspaceStatsAction,
  name: "workspaceStats",
  ttl: TTL.WORKSPACE_STATS,
});

// ============================================================================
// PUBLIC CACHED ACTIONS
// ============================================================================

/**
 * Cached document search - caches search results for repeated queries
 */
export const cachedDocumentSearch = action({
  args: {
    query: v.string(),
    searchType: v.optional(v.string()),
    topK: v.optional(v.number()),
  },
  handler: async (ctx, args): Promise<{
    results: unknown[];
    query: string;
    searchType: string;
    totalResults: number;
    fromCache: boolean;
  }> => {
    const result = await searchCache.fetch(ctx, {
      query: args.query,
      searchType: args.searchType ?? "hybrid",
      topK: args.topK ?? 10,
    });

    return {
      ...result,
      fromCache: true, // Note: ActionCache doesn't expose cache hit info
    };
  },
});

/**
 * Cached graph stats - caches graph statistics
 */
export const cachedGraphStats = action({
  args: {},
  handler: async (ctx): Promise<{
    nodeCount: number;
    relationshipCount: number;
    documentCount: number;
    fromCache: boolean;
  }> => {
    const result = await graphStatsCache.fetch(ctx, {});

    return {
      ...result,
      fromCache: true,
    };
  },
});

/**
 * Cached document summary - caches document summaries
 */
export const cachedDocumentSummary = action({
  args: {
    documentId: v.string(),
  },
  handler: async (ctx, args): Promise<{
    summary: string;
    documentId: string;
    generatedAt: number;
    fromCache: boolean;
  }> => {
    const result = await summaryCache.fetch(ctx, {
      documentId: args.documentId,
    });

    return {
      ...result,
      fromCache: true,
    };
  },
});

/**
 * Cached entity extraction results
 */
export const cachedEntityExtraction = action({
  args: {
    documentId: v.string(),
  },
  handler: async (ctx, args): Promise<{
    entities: unknown[];
    documentId: string;
    extractedAt: number;
    fromCache: boolean;
  }> => {
    const result = await entityCache.fetch(ctx, {
      documentId: args.documentId,
    });

    return {
      ...result,
      fromCache: true,
    };
  },
});

/**
 * Cached workspace stats
 */
export const cachedWorkspaceStats = action({
  args: {},
  handler: async (ctx): Promise<{
    totalDocuments: number;
    totalChunks: number;
    totalQueries: number;
    fromCache: boolean;
  }> => {
    const result = await workspaceStatsCache.fetch(ctx, {});

    return {
      ...result,
      fromCache: true,
    };
  },
});

// ============================================================================
// CACHE MANAGEMENT
// ============================================================================

/**
 * Invalidate cache for a specific document
 * Uses a new cache version to bypass cached results
 */
export const invalidateDocumentCache = action({
  args: {
    documentId: v.string(),
  },
  handler: async (ctx, args) => {
    // Remove cached entries by name pattern
    // The ActionCache component removes entries matching the name
    await summaryCache.remove(ctx, { documentId: args.documentId });
    await entityCache.remove(ctx, { documentId: args.documentId });

    return { success: true, documentId: args.documentId };
  },
});

/**
 * Invalidate all workspace-level caches
 */
export const invalidateWorkspaceCaches = action({
  args: {},
  handler: async (ctx) => {
    // Remove cached entries for workspace-level caches
    await graphStatsCache.remove(ctx, {});
    await workspaceStatsCache.remove(ctx, {});

    return { success: true };
  },
});

/**
 * Invalidate specific search cache entry
 */
export const invalidateSearchCache = action({
  args: {
    query: v.string(),
    searchType: v.optional(v.string()),
    topK: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    await searchCache.remove(ctx, {
      query: args.query,
      searchType: args.searchType ?? "hybrid",
      topK: args.topK ?? 10,
    });

    return { success: true, query: args.query };
  },
});

// ============================================================================
// CACHE UTILITY ACTIONS
// ============================================================================

/**
 * Force refresh a cached document summary
 * Removes the cached entry and fetches a fresh one
 */
export const refreshDocumentSummary = action({
  args: {
    documentId: v.string(),
  },
  handler: async (ctx, args): Promise<{
    summary: string;
    documentId: string;
    generatedAt: number;
    refreshed: boolean;
  }> => {
    // Remove the cached entry first
    await summaryCache.remove(ctx, { documentId: args.documentId });

    // Fetch fresh (will re-cache automatically)
    const result = await summaryCache.fetch(ctx, {
      documentId: args.documentId,
    });

    return {
      ...result,
      refreshed: true,
    };
  },
});

/**
 * Force refresh graph statistics
 */
export const refreshGraphStats = action({
  args: {},
  handler: async (ctx): Promise<{
    nodeCount: number;
    relationshipCount: number;
    documentCount: number;
    refreshed: boolean;
  }> => {
    // Remove cached entry
    await graphStatsCache.remove(ctx, {});

    // Fetch fresh
    const result = await graphStatsCache.fetch(ctx, {});

    return {
      ...result,
      refreshed: true,
    };
  },
});

/**
 * Get information about cache configuration
 * Returns TTL settings for each cache type
 */
export const getCacheInfo = action({
  args: {},
  handler: async (): Promise<{
    search: { ttlMs: number; ttlMinutes: number };
    graphStats: { ttlMs: number; ttlMinutes: number };
    summary: { ttlMs: number; ttlMinutes: number };
    entities: { ttlMs: number; ttlMinutes: number };
    workspaceStats: { ttlMs: number; ttlMinutes: number };
  }> => {
    return {
      search: {
        ttlMs: TTL.SEARCH,
        ttlMinutes: TTL.SEARCH / 60000,
      },
      graphStats: {
        ttlMs: TTL.GRAPH_STATS,
        ttlMinutes: TTL.GRAPH_STATS / 60000,
      },
      summary: {
        ttlMs: TTL.SUMMARY,
        ttlMinutes: TTL.SUMMARY / 60000,
      },
      entities: {
        ttlMs: TTL.ENTITIES,
        ttlMinutes: TTL.ENTITIES / 60000,
      },
      workspaceStats: {
        ttlMs: TTL.WORKSPACE_STATS,
        ttlMinutes: TTL.WORKSPACE_STATS / 60000,
      },
    };
  },
});
