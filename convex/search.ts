import { v } from "convex/values";
import { query, mutation, internalMutation } from "./_generated/server";
import type { Doc, Id } from "./_generated/dataModel";
import type { PaginationOptions } from "convex/server";
import { paginationOptsValidator } from "convex/server";

// ============================================================================
// GLOBAL SEARCH
// ============================================================================

/**
 * Search across all content types
 */
export const globalSearch = query({
  args: {
    query: v.string(),
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    contentTypes: v.optional(v.array(v.string())), // ["documents", "chunks", "entities", "queries"]
    limit: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const limit = args.limit ?? 50;
    const searchQuery = args.query.toLowerCase();
    const contentTypes = args.contentTypes ?? [
      "documents",
      "chunks",
      "entities",
      "queries",
    ];

    const results: any[] = [];

    // Search documents
    if (contentTypes.includes("documents")) {
      const documents = args.workspaceId
        ? await ctx.db
            .query("documents")
            .withIndex("by_workspace", (q: any) =>
              q.eq("workspaceId", args.workspaceId)
            )
            .collect()
        : await ctx.db
            .query("documents")
            .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
            .collect();

      const matchedDocs = documents
        .filter((doc: any) => doc.filename.toLowerCase().includes(searchQuery))
        .map((doc: any) => ({
          type: "document",
          id: doc._id,
          title: doc.filename,
          preview: `${doc.fileType} • ${doc.status}`,
          timestamp: doc.uploadedAt,
          data: doc,
        }));

      results.push(...matchedDocs);
    }

    // Search chunks
    if (contentTypes.includes("chunks")) {
      const allDocuments = args.workspaceId
        ? await ctx.db
            .query("documents")
            .withIndex("by_workspace", (q: any) =>
              q.eq("workspaceId", args.workspaceId)
            )
            .collect()
        : await ctx.db
            .query("documents")
            .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
            .collect();

      const documentIds = allDocuments.map((d: any) => d._id);

      for (const docId of documentIds.slice(0, 10)) {
        // Limit to first 10 docs for performance
        const chunks = await ctx.db
          .query("chunks")
          .withIndex("by_document", (q: any) => q.eq("documentId", docId))
          .collect();

        const matchedChunks = chunks
          .filter((chunk: any) => chunk.content.toLowerCase().includes(searchQuery))
          .map((chunk: any) => ({
            type: "chunk",
            id: chunk._id,
            title: chunk.content.substring(0, 100) + "...",
            preview: `Chunk ${chunk.chunkIndex}`,
            timestamp: 0,
            data: chunk,
          }));

        results.push(...matchedChunks.slice(0, 5)); // Max 5 chunks per document
      }
    }

    // Search entities
    if (contentTypes.includes("entities")) {
      const allDocuments = args.workspaceId
        ? await ctx.db
            .query("documents")
            .withIndex("by_workspace", (q: any) =>
              q.eq("workspaceId", args.workspaceId)
            )
            .collect()
        : await ctx.db
            .query("documents")
            .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
            .collect();

      const documentIds = allDocuments.map((d: any) => d._id);

      for (const docId of documentIds.slice(0, 10)) {
        const entities = await ctx.db
          .query("entities")
          .withIndex("by_document", (q: any) => q.eq("documentId", docId))
          .collect();

        const matchedEntities = entities
          .filter((entity: any) => entity.name.toLowerCase().includes(searchQuery))
          .map((entity: any) => ({
            type: "entity",
            id: entity._id,
            title: entity.name,
            preview: entity.entityType,
            timestamp: 0,
            data: entity,
          }));

        results.push(...matchedEntities);
      }
    }

    // Search queries
    if (contentTypes.includes("queries")) {
      const queries = args.workspaceId
        ? await ctx.db
            .query("queries")
            .withIndex("by_workspace", (q: any) =>
              q.eq("workspaceId", args.workspaceId)
            )
            .collect()
        : await ctx.db
            .query("queries")
            .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
            .collect();

      const matchedQueries = queries
        .filter(
          (query: any) =>
            query.question.toLowerCase().includes(searchQuery) ||
            query.answer?.toLowerCase().includes(searchQuery)
        )
        .map((query: any) => ({
          type: "query",
          id: query._id,
          title: query.question,
          preview: query.answer?.substring(0, 100) + "..." || "No answer yet",
          timestamp: query.createdAt,
          data: query,
        }));

      results.push(...matchedQueries);
    }

    // Sort by relevance (simple: by timestamp for now)
    results.sort((a, b) => b.timestamp - a.timestamp);

    return results.slice(0, limit);
  },
});

/**
 * Search documents with filters
 */
export const searchDocuments = query({
  args: {
    query: v.string(),
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    fileType: v.optional(v.string()),
    status: v.optional(v.string()),
    tags: v.optional(v.array(v.string())),
    dateFrom: v.optional(v.number()),
    dateTo: v.optional(v.number()),
    paginationOpts: paginationOptsValidator,
  },
  handler: async (ctx, args) => {
    const baseQuery = args.workspaceId
      ? ctx.db
          .query("documents")
          .withIndex("by_workspace", (q: any) =>
            q.eq("workspaceId", args.workspaceId)
          )
      : ctx.db
          .query("documents")
          .withIndex("by_user", (q: any) => q.eq("userId", args.userId));

    const results = await baseQuery.order("desc").paginate(args.paginationOpts);

    // Filter results
    const searchQuery = args.query.toLowerCase();
    const filtered = results.page.filter((doc: any) => {
      // Text search
      if (
        searchQuery &&
        !doc.filename.toLowerCase().includes(searchQuery) &&
        !(doc.metadata.url || "").toLowerCase().includes(searchQuery)
      ) {
        return false;
      }

      // File type filter
      if (args.fileType && doc.fileType !== args.fileType) {
        return false;
      }

      // Status filter
      if (args.status && doc.status !== args.status) {
        return false;
      }

      // Tags filter
      if (args.tags && args.tags.length > 0) {
        const docTags = doc.tags || [];
        if (!args.tags.some((tag: string) => docTags.includes(tag))) {
          return false;
        }
      }

      // Date range filter
      if (args.dateFrom && doc.uploadedAt < args.dateFrom) {
        return false;
      }
      if (args.dateTo && doc.uploadedAt > args.dateTo) {
        return false;
      }

      return true;
    });

    return {
      ...results,
      page: filtered,
    };
  },
});

// ============================================================================
// QUERY CACHING
// ============================================================================

/**
 * Get cached query result
 */
export const getCachedQuery = query({
  args: {
    questionHash: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    const cached = await ctx.db
      .query("queryCache")
      .withIndex("by_hash", (q: any) => q.eq("questionHash", args.questionHash))
      .first();

    if (!cached) {
      return null;
    }

    // Check if expired
    if (cached.expiresAt && cached.expiresAt < Date.now()) {
      // Cache is expired, return null (caller should remove it)
      return null;
    }

    return {
      answer: cached.answer,
      citations: cached.citations,
      metadata: cached.metadata,
      hitCount: cached.hitCount,
    };
  },
});

/**
 * Update cache hit count and last accessed time
 */
export const updateCacheHitCount = internalMutation({
  args: {
    cacheId: v.id("queryCache"),
  },
  handler: async (ctx: any, args: any) => {
    const cached = await ctx.db.get(args.cacheId);
    if (cached) {
      await ctx.db.patch(args.cacheId, {
        hitCount: cached.hitCount + 1,
        lastAccessedAt: Date.now(),
      });
    }
  },
});

/**
 * Clear expired cache entry
 */
export const clearExpiredCache = internalMutation({
  args: {
    cacheId: v.id("queryCache"),
  },
  handler: async (ctx: any, args: any) => {
    await ctx.db.delete(args.cacheId);
  },
});

/**
 * Cache query result
 */
export const cacheQuery = mutation({
  args: {
    questionHash: v.string(),
    question: v.string(),
    answer: v.string(),
    citations: v.array(v.any()),
    metadata: v.optional(v.any()),
    ttlHours: v.optional(v.number()),
  },
  handler: async (ctx: any, args: any) => {
    const now = Date.now();
    const ttl = args.ttlHours ?? 24; // Default 24 hours
    const expiresAt = now + ttl * 60 * 60 * 1000;

    // Check if already cached
    const existing = await ctx.db
      .query("queryCache")
      .withIndex("by_hash", (q: any) => q.eq("questionHash", args.questionHash))
      .first();

    if (existing) {
      // Update existing cache
      await ctx.db.patch(existing._id, {
        answer: args.answer,
        citations: args.citations,
        metadata: args.metadata,
        lastAccessedAt: now,
        expiresAt,
      });
      return existing._id;
    }

    // Create new cache entry
    return await ctx.db.insert("queryCache", {
      questionHash: args.questionHash,
      question: args.question,
      answer: args.answer,
      citations: args.citations,
      metadata: args.metadata,
      hitCount: 0,
      createdAt: now,
      lastAccessedAt: now,
      expiresAt,
    });
  },
});

/**
 * Clear all expired cache entries
 */
export const clearAllExpiredCache = mutation({
  args: {},
  handler: async (ctx: any) => {
    const now = Date.now();
    const allCached = await ctx.db
      .query("queryCache")
      .withIndex("by_expires_at")
      .collect();

    let deletedCount = 0;
    for (const cached of allCached) {
      if (cached.expiresAt && cached.expiresAt < now) {
        await ctx.db.delete(cached._id);
        deletedCount++;
      }
    }

    return { deletedCount };
  },
});

/**
 * Get cache statistics
 */
export const getCacheStats = query({
  args: {},
  handler: async (ctx) => {
    const allCached = await ctx.db.query("queryCache").collect();

    const totalHits = allCached.reduce((sum: number, cache: any) => sum + cache.hitCount, 0);
    const avgHits =
      allCached.length > 0 ? Math.round(totalHits / allCached.length) : 0;

    const now = Date.now();
    const activeCache = allCached.filter(
      (c: any) => !c.expiresAt || c.expiresAt > now
    );

    return {
      totalEntries: allCached.length,
      activeEntries: activeCache.length,
      expiredEntries: allCached.length - activeCache.length,
      totalHits,
      averageHits: avgHits,
    };
  },
});

// ============================================================================
// PAGINATION HELPERS
// ============================================================================

/**
 * Get paginated documents
 */
export const getPaginatedDocuments = query({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    paginationOpts: paginationOptsValidator,
  },
  handler: async (ctx, args) => {
    const query = args.workspaceId
      ? ctx.db
          .query("documents")
          .withIndex("by_workspace", (q: any) =>
            q.eq("workspaceId", args.workspaceId)
          )
      : ctx.db
          .query("documents")
          .withIndex("by_user", (q: any) => q.eq("userId", args.userId));

    return await query.order("desc").paginate(args.paginationOpts);
  },
});

/**
 * Get paginated queries
 */
export const getPaginatedQueries = query({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    paginationOpts: paginationOptsValidator,
  },
  handler: async (ctx, args) => {
    const query = args.workspaceId
      ? ctx.db
          .query("queries")
          .withIndex("by_workspace", (q: any) =>
            q.eq("workspaceId", args.workspaceId)
          )
      : ctx.db
          .query("queries")
          .withIndex("by_user", (q: any) => q.eq("userId", args.userId));

    return await query.order("desc").paginate(args.paginationOpts);
  },
});

/**
 * Get paginated chunks for a document
 */
export const getPaginatedChunks = query({
  args: {
    documentId: v.id("documents"),
    paginationOpts: paginationOptsValidator,
  },
  handler: async (ctx, args) => {
    return await ctx.db
      .query("chunks")
      .withIndex("by_document", (q: any) => q.eq("documentId", args.documentId))
      .order("asc")
      .paginate(args.paginationOpts);
  },
});
