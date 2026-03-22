import { v } from "convex/values";
import { mutation, query } from "./_generated/server";

/**
 * Create a new query
 */
export const createQuery = mutation({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    question: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    const queryId = await ctx.db.insert("queries", {
      userId: args.userId,
      workspaceId: args.workspaceId,
      question: args.question,
      status: "pending",
      createdAt: Date.now(),
    });

    return queryId;
  },
});

/**
 * Update query with answer
 */
export const updateQuery = mutation({
  args: {
    queryId: v.id("queries"),
    answer: v.optional(v.string()),
    status: v.union(
      v.literal("pending"),
      v.literal("processing"),
      v.literal("completed"),
      v.literal("failed")
    ),
    metadata: v.optional(
      v.object({
        retrievalMethod: v.optional(v.string()),
        chunksUsed: v.optional(v.number()),
        processingTime: v.optional(v.number()),
        model: v.optional(v.string()),
        confidence: v.optional(v.number()),
        answerMode: v.optional(v.string()),
        grounded: v.optional(v.boolean()),
        expanded: v.optional(v.boolean()),
        reranked: v.optional(v.boolean()),
      })
    ),
  },
  handler: async (ctx: any, args: any) => {
    const { queryId, ...updates } = args;

    // Remove undefined values
    const cleanUpdates = Object.fromEntries(
      Object.entries(updates).filter(([_, value]) => value !== undefined)
    );

    await ctx.db.patch(queryId, cleanUpdates);

    return queryId;
  },
});

/**
 * Update query with answer from the AI service integration.
 */
export const updateResult = mutation({
  args: {
    queryId: v.id("queries"),
    answer: v.optional(v.string()),
    status: v.union(
      v.literal("pending"),
      v.literal("processing"),
      v.literal("completed"),
      v.literal("failed")
    ),
    metadata: v.optional(
      v.object({
        retrievalMethod: v.optional(v.string()),
        chunksUsed: v.optional(v.number()),
        processingTime: v.optional(v.number()),
        model: v.optional(v.string()),
        confidence: v.optional(v.number()),
        answerMode: v.optional(v.string()),
        grounded: v.optional(v.boolean()),
        expanded: v.optional(v.boolean()),
        reranked: v.optional(v.boolean()),
      })
    ),
  },
  handler: async (ctx: any, args: any) => {
    const { queryId, ...updates } = args;

    const cleanUpdates = Object.fromEntries(
      Object.entries(updates).filter(([_, value]) => value !== undefined)
    );

    if (cleanUpdates.status === "completed") {
      cleanUpdates.completedAt = Date.now();
    }

    await ctx.db.patch(queryId, cleanUpdates);
    return queryId;
  },
});

/**
 * Save citations from the AI service integration.
 */
export const saveCitations = mutation({
  args: {
    queryId: v.string(),
    citations: v.array(
      v.object({
        queryId: v.optional(v.string()),
        sourceType: v.string(),
        sourceFile: v.string(),
        documentId: v.optional(v.string()),
        url: v.optional(v.string()),
        snippet: v.string(),
        relevanceScore: v.optional(v.number()),
        sourceScore: v.optional(v.number()),
        rerankScore: v.optional(v.number()),
        sourceTitle: v.optional(v.string()),
        supportSpan: v.optional(v.string()),
        pageNumber: v.optional(v.number()),
        timestampStart: v.optional(v.number()),
        timestampEnd: v.optional(v.number()),
      })
    ),
  },
  handler: async (ctx: any, args: any) => {
    const citationIds = [];

    for (const citation of args.citations) {
      const citationId = await ctx.db.insert("citations", {
        queryId: citation.queryId ?? args.queryId,
        sourceType: citation.sourceType,
        sourceFile: citation.sourceFile,
        documentId: citation.documentId,
        url: citation.url,
        snippet: citation.snippet,
        relevanceScore: citation.relevanceScore,
        sourceScore: citation.sourceScore,
        rerankScore: citation.rerankScore,
        sourceTitle: citation.sourceTitle,
        supportSpan: citation.supportSpan,
        pageNumber: citation.pageNumber,
        timestampStart: citation.timestampStart,
        timestampEnd: citation.timestampEnd,
      });
      citationIds.push(citationId);
    }

    return citationIds;
  },
});

/**
 * Get user queries
 */
export const getUserQueries = query({
  args: {
    userId: v.id("users"),
    limit: v.optional(v.number()),
  },
  handler: async (ctx: any, args: any) => {
    const limit = args.limit ?? 50;

    const queries = await ctx.db
      .query("queries")
      .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
      .order("desc")
      .take(limit);

    return queries;
  },
});

/**
 * Get workspace queries
 */
export const getWorkspaceQueries = query({
  args: {
    workspaceId: v.id("workspaces"),
    limit: v.optional(v.number()),
  },
  handler: async (ctx: any, args: any) => {
    const limit = args.limit ?? 50;

    const queries = await ctx.db
      .query("queries")
      .withIndex("by_workspace", (q: any) => q.eq("workspaceId", args.workspaceId))
      .order("desc")
      .take(limit);

    return queries;
  },
});

/**
 * Get query by ID
 */
export const getQuery = query({
  args: {
    queryId: v.id("queries"),
  },
  handler: async (ctx: any, args: any) => {
    const query = await ctx.db.get(args.queryId);
    return query;
  },
});

/**
 * Get query with citations
 */
export const getQueryWithCitations = query({
  args: {
    queryId: v.id("queries"),
  },
  handler: async (ctx: any, args: any) => {
    const query = await ctx.db.get(args.queryId);

    if (!query) {
      return null;
    }

    const citations = await ctx.db
      .query("citations")
      .withIndex("by_query", (q: any) => q.eq("queryId", args.queryId.toString()))
      .collect();

    return {
      ...query,
      citations,
    };
  },
});

/**
 * Delete a query
 */
export const deleteQuery = mutation({
  args: {
    queryId: v.id("queries"),
  },
  handler: async (ctx: any, args: any) => {
    // Delete associated citations
    const citations = await ctx.db
      .query("citations")
      .withIndex("by_query", (q: any) => q.eq("queryId", args.queryId.toString()))
      .collect();

    for (const citation of citations) {
      await ctx.db.delete(citation._id);
    }

    // Delete the query
    await ctx.db.delete(args.queryId);

    return { success: true };
  },
});

/**
 * Get recent queries across all users (for admin/analytics)
 */
export const getRecentQueries = query({
  args: {
    limit: v.optional(v.number()),
  },
  handler: async (ctx: any, args: any) => {
    const limit = args.limit ?? 50;

    const queries = await ctx.db
      .query("queries")
      .order("desc")
      .take(limit);

    return queries;
  },
});
