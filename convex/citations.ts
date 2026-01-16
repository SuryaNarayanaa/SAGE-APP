import { v } from "convex/values";
import { mutation, query } from "./_generated/server";
import type { Id } from "./_generated/dataModel";

/**
 * Create a new citation
 */
export const createCitation = mutation({
  args: {
    queryId: v.optional(v.string()),
    sourceType: v.string(),
    sourceFile: v.string(),
    documentId: v.optional(v.id("documents")),
    chunkId: v.optional(v.id("chunks")),
    pageNumber: v.optional(v.number()),
    timestampStart: v.optional(v.number()),
    timestampEnd: v.optional(v.number()),
    url: v.optional(v.string()),
    snippet: v.string(),
    relevanceScore: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const citationId = await ctx.db.insert("citations", args);
    return citationId;
  },
});

/**
 * Batch create citations
 */
export const createCitations = mutation({
  args: {
    citations: v.array(
      v.object({
        queryId: v.optional(v.string()),
        sourceType: v.string(),
        sourceFile: v.string(),
        documentId: v.optional(v.id("documents")),
        chunkId: v.optional(v.id("chunks")),
        pageNumber: v.optional(v.number()),
        timestampStart: v.optional(v.number()),
        timestampEnd: v.optional(v.number()),
        url: v.optional(v.string()),
        snippet: v.string(),
        relevanceScore: v.optional(v.number()),
      })
    ),
  },
  handler: async (ctx, args) => {
    const citationIds: Id<"citations">[] = [];

    for (const citation of args.citations) {
      const citationId = await ctx.db.insert("citations", citation);
      citationIds.push(citationId);
    }

    return citationIds;
  },
});

/**
 * Update a citation
 */
export const updateCitation = mutation({
  args: {
    citationId: v.id("citations"),
    queryId: v.optional(v.string()),
    sourceType: v.optional(v.string()),
    sourceFile: v.optional(v.string()),
    pageNumber: v.optional(v.number()),
    timestampStart: v.optional(v.number()),
    timestampEnd: v.optional(v.number()),
    url: v.optional(v.string()),
    snippet: v.optional(v.string()),
    relevanceScore: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const { citationId, ...updates } = args;

    // Remove undefined values
    const cleanUpdates = Object.fromEntries(
      Object.entries(updates).filter(([_, value]) => value !== undefined)
    );

    await ctx.db.patch(citationId, cleanUpdates);

    return citationId;
  },
});

/**
 * Delete a citation
 */
export const deleteCitation = mutation({
  args: {
    citationId: v.id("citations"),
  },
  handler: async (ctx, args) => {
    await ctx.db.delete(args.citationId);
    return { success: true };
  },
});

/**
 * Get all citations for a query
 */
export const getQueryCitations = query({
  args: {
    queryId: v.string(),
  },
  handler: async (ctx, args) => {
    const citations = await ctx.db
      .query("citations")
      .withIndex("by_query", (q) => q.eq("queryId", args.queryId))
      .collect();

    // Sort by relevance score (descending)
    const sortedCitations = citations.sort((a, b) => {
      const scoreA = a.relevanceScore ?? 0;
      const scoreB = b.relevanceScore ?? 0;
      return scoreB - scoreA;
    });

    return sortedCitations;
  },
});

/**
 * Get all citations for a document
 */
export const getDocumentCitations = query({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    const citations = await ctx.db
      .query("citations")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    return citations;
  },
});

/**
 * Get citations for a specific chunk
 */
export const getChunkCitations = query({
  args: {
    chunkId: v.id("chunks"),
  },
  handler: async (ctx, args) => {
    const citations = await ctx.db
      .query("citations")
      .withIndex("by_chunk", (q) => q.eq("chunkId", args.chunkId))
      .collect();

    return citations;
  },
});

/**
 * Get a single citation by ID
 */
export const getCitation = query({
  args: {
    citationId: v.id("citations"),
  },
  handler: async (ctx, args) => {
    const citation = await ctx.db.get(args.citationId);
    return citation;
  },
});

/**
 * Get citation with full context (document and chunk)
 */
export const getCitationWithContext = query({
  args: {
    citationId: v.id("citations"),
  },
  handler: async (ctx, args) => {
    const citation = await ctx.db.get(args.citationId);

    if (!citation) {
      return null;
    }

    let document = null;
    let chunk = null;

    if (citation.documentId) {
      document = await ctx.db.get(citation.documentId);
    }

    if (citation.chunkId) {
      chunk = await ctx.db.get(citation.chunkId);
    }

    return {
      citation,
      document,
      chunk,
    };
  },
});

/**
 * Get citations by source type
 */
export const getCitationsBySourceType = query({
  args: {
    sourceType: v.string(),
    queryId: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    let citations;

    if (args.queryId) {
      const allCitations = await ctx.db
        .query("citations")
        .withIndex("by_query", (q) => q.eq("queryId", args.queryId))
        .collect();

      citations = allCitations.filter((c) => c.sourceType === args.sourceType);
    } else {
      citations = await ctx.db.query("citations").collect();
      citations = citations.filter((c) => c.sourceType === args.sourceType);
    }

    return citations;
  },
});

/**
 * Get citation statistics for a query
 */
export const getQueryCitationStats = query({
  args: {
    queryId: v.string(),
  },
  handler: async (ctx, args) => {
    const citations = await ctx.db
      .query("citations")
      .withIndex("by_query", (q) => q.eq("queryId", args.queryId))
      .collect();

    // Group by source type
    const sourceTypeCounts: Record<string, number> = {};
    citations.forEach((citation) => {
      sourceTypeCounts[citation.sourceType] =
        (sourceTypeCounts[citation.sourceType] || 0) + 1;
    });

    // Calculate average relevance score
    const scores = citations
      .map((c) => c.relevanceScore)
      .filter((score): score is number => score !== undefined);

    const avgRelevanceScore =
      scores.length > 0
        ? scores.reduce((sum, score) => sum + score, 0) / scores.length
        : 0;

    return {
      totalCitations: citations.length,
      sourceTypeCounts,
      avgRelevanceScore,
    };
  },
});

/**
 * Get citations by page number (for PDFs)
 */
export const getCitationsByPage = query({
  args: {
    documentId: v.id("documents"),
    pageNumber: v.number(),
  },
  handler: async (ctx, args) => {
    const allCitations = await ctx.db
      .query("citations")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    const pageCitations = allCitations.filter(
      (c) => c.pageNumber === args.pageNumber
    );

    return pageCitations;
  },
});

/**
 * Get citations by timestamp range (for audio/video)
 */
export const getCitationsByTimeRange = query({
  args: {
    documentId: v.id("documents"),
    startTime: v.number(),
    endTime: v.number(),
  },
  handler: async (ctx, args) => {
    const allCitations = await ctx.db
      .query("citations")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    const timeRangeCitations = allCitations.filter((c) => {
      if (c.timestampStart === undefined || c.timestampEnd === undefined) {
        return false;
      }
      return (
        c.timestampStart >= args.startTime && c.timestampEnd <= args.endTime
      );
    });

    return timeRangeCitations;
  },
});
