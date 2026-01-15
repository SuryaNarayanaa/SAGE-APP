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
