/**
 * Internal helpers for Convex - used by webhooks and internal actions
 */
import { v } from "convex/values";
import { internalMutation, internalQuery } from "./_generated/server";
import type { Id } from "./_generated/dataModel";

// ============================================================================
// INTERNAL DOCUMENT HELPERS
// ============================================================================

/**
 * Internal mutation to update document status (called from webhooks)
 */
export const updateDocumentStatus = internalMutation({
  args: {
    documentId: v.id("documents"),
    status: v.union(
      v.literal("uploading"),
      v.literal("processing"),
      v.literal("completed"),
      v.literal("failed")
    ),
    error: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const updates: any = {
      status: args.status,
    };

    if (args.error) updates.error = args.error;
    if (args.status === "completed") {
      updates.processingCompletedAt = Date.now();
    }

    await ctx.db.patch(args.documentId, updates);
    return args.documentId;
  },
});

/**
 * Internal query to get document
 */
export const getDocument = internalQuery({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    return await ctx.db.get(args.documentId);
  },
});

// ============================================================================
// INTERNAL CHUNK HELPERS
// ============================================================================

/**
 * Internal mutation to create chunks (called from webhooks)
 */
export const createChunks = internalMutation({
  args: {
    chunks: v.array(
      v.object({
        documentId: v.id("documents"),
        content: v.string(),
        chunkIndex: v.number(),
        embedding: v.optional(v.array(v.number())),
        pageNumber: v.optional(v.number()),
        timestampStart: v.optional(v.number()),
        timestampEnd: v.optional(v.number()),
        boundingBox: v.optional(
          v.object({
            x: v.number(),
            y: v.number(),
            w: v.number(),
            h: v.number(),
          })
        ),
        neo4jId: v.optional(v.string()),
      })
    ),
  },
  handler: async (ctx, args) => {
    const chunkIds: Id<"chunks">[] = [];

    for (const chunk of args.chunks) {
      const chunkId = await ctx.db.insert("chunks", chunk);
      chunkIds.push(chunkId);
    }

    return chunkIds;
  },
});

/**
 * Internal query to get document chunks
 */
export const getDocumentChunks = internalQuery({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    return await ctx.db
      .query("chunks")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .order("asc")
      .collect();
  },
});

/**
 * Internal query to get a single chunk
 */
export const getChunk = internalQuery({
  args: {
    chunkId: v.id("chunks"),
  },
  handler: async (ctx, args) => {
    return await ctx.db.get(args.chunkId);
  },
});

// ============================================================================
// INTERNAL ENTITY HELPERS
// ============================================================================

/**
 * Internal mutation to create entities (called from webhooks)
 */
export const createEntities = internalMutation({
  args: {
    entities: v.array(
      v.object({
        name: v.string(),
        entityType: v.string(),
        documentId: v.id("documents"),
        chunkIds: v.array(v.id("chunks")),
        metadata: v.optional(
          v.object({
            description: v.optional(v.string()),
            confidence: v.optional(v.number()),
            aliases: v.optional(v.array(v.string())),
          })
        ),
        neo4jId: v.optional(v.string()),
      })
    ),
  },
  handler: async (ctx, args) => {
    const entityIds: Id<"entities">[] = [];

    for (const entity of args.entities) {
      const entityId = await ctx.db.insert("entities", entity);
      entityIds.push(entityId);
    }

    return entityIds;
  },
});

// ============================================================================
// INTERNAL JOB HELPERS
// ============================================================================

/**
 * Internal mutation to create a job
 */
export const createJob = internalMutation({
  args: {
    documentId: v.optional(v.id("documents")),
    jobType: v.string(),
    progress: v.optional(v.number()),
    result: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    const now = Date.now();

    const jobId = await ctx.db.insert("jobs", {
      documentId: args.documentId,
      jobType: args.jobType,
      status: "pending",
      progress: args.progress ?? 0,
      createdAt: now,
      updatedAt: now,
      result: args.result,
    });

    return jobId;
  },
});

/**
 * Internal mutation to update job status
 */
export const updateJobStatus = internalMutation({
  args: {
    jobId: v.id("jobs"),
    status: v.union(
      v.literal("pending"),
      v.literal("running"),
      v.literal("completed"),
      v.literal("failed")
    ),
    progress: v.optional(v.number()),
    error: v.optional(v.string()),
    result: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    const { jobId, ...updates } = args;

    await ctx.db.patch(jobId, {
      ...updates,
      updatedAt: Date.now(),
    });

    return jobId;
  },
});

/**
 * Internal mutation to complete a job
 */
export const completeJob = internalMutation({
  args: {
    jobId: v.id("jobs"),
    result: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.jobId, {
      status: "completed",
      progress: 100,
      result: args.result,
      updatedAt: Date.now(),
    });

    return args.jobId;
  },
});

/**
 * Internal mutation to update job progress by document ID
 * Used by the progress webhook to update processing status in real-time
 */
export const updateJobProgress = internalMutation({
  args: {
    documentId: v.id("documents"),
    step: v.string(),
    progress: v.number(),
    message: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    // Find existing job for this document and step
    const existingJobs = await ctx.db
      .query("jobs")
      .withIndex("by_document_and_type", (q) =>
        q.eq("documentId", args.documentId).eq("jobType", args.step)
      )
      .collect();

    // Get the most recent active job
    const activeJob = existingJobs.find(
      (j) => j.status === "running" || j.status === "pending"
    );

    const now = Date.now();

    if (activeJob) {
      // Update existing job
      await ctx.db.patch(activeJob._id, {
        progress: args.progress,
        status: args.progress >= 100 ? "completed" : "running",
        updatedAt: now,
        result: args.message ? { message: args.message } : activeJob.result,
      });
      return activeJob._id;
    } else {
      // Create new job for this step
      const jobId = await ctx.db.insert("jobs", {
        documentId: args.documentId,
        jobType: args.step,
        status: args.progress >= 100 ? "completed" : "running",
        progress: args.progress,
        createdAt: now,
        updatedAt: now,
        result: args.message ? { message: args.message } : undefined,
      });
      return jobId;
    }
  },
});

// ============================================================================
// INTERNAL QUERY HELPERS
// ============================================================================

/**
 * Internal mutation to create a query record
 */
export const createQuery = internalMutation({
  args: {
    userId: v.string(),
    question: v.string(),
    workspaceId: v.optional(v.id("workspaces")),
  },
  handler: async (ctx, args) => {
    // Need to convert userId string to Id if possible
    // For now, we'll just store as a query without userId validation
    const queryId = await ctx.db.insert("queries", {
      userId: args.userId as any, // Relaxed for webhook compatibility
      workspaceId: args.workspaceId,
      question: args.question,
      status: "pending",
      createdAt: Date.now(),
    });

    return queryId;
  },
});

/**
 * Internal mutation to update a query with answer
 */
export const updateQuery = internalMutation({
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
      })
    ),
  },
  handler: async (ctx, args) => {
    const { queryId, ...updates } = args;

    const cleanUpdates: any = {
      status: updates.status,
    };
    
    if (updates.answer) cleanUpdates.answer = updates.answer;
    if (updates.metadata) cleanUpdates.metadata = updates.metadata;
    if (updates.status === "completed") {
      cleanUpdates.completedAt = Date.now();
    }

    await ctx.db.patch(queryId, cleanUpdates);
    return queryId;
  },
});

// ============================================================================
// INTERNAL CITATION HELPERS
// ============================================================================

/**
 * Internal mutation to create citations
 */
export const createCitations = internalMutation({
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
