import { v } from "convex/values";
import { mutation, query } from "./_generated/server";
import { internal } from "./_generated/api";

/**
 * Upload a new document
 */
export const uploadDocument = mutation({
  args: {
    filename: v.string(),
    fileType: v.string(),
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    storageId: v.optional(v.string()),
    isPublic: v.optional(v.boolean()),
    tags: v.optional(v.array(v.string())),
    metadata: v.object({
      size: v.number(),
      pageCount: v.optional(v.number()),
      duration: v.optional(v.number()),
      url: v.optional(v.string()),
      mimeType: v.optional(v.string()),
    }),
  },
  handler: async (ctx, args) => {
    const documentId = await ctx.db.insert("documents", {
      filename: args.filename,
      fileType: args.fileType,
      uploadedAt: Date.now(),
      storageId: args.storageId,
      status: "uploading",
      userId: args.userId,
      workspaceId: args.workspaceId,
      isPublic: args.isPublic,
      tags: args.tags,
      metadata: args.metadata,
      processingStartedAt: Date.now(),
    });

    return documentId;
  },
});


export const updateStatus = mutation({
  args: {
    documentId: v.id("documents"),
    status: v.union(
      v.literal("uploading"),
      v.literal("processing"),
      v.literal("completed"),
      v.literal("failed")
    ),
    error: v.optional(v.string()),
    metadata: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    const updates: any = {
      status: args.status,
    };
    
    if (args.error) updates.error = args.error;
    if (args.metadata) {
      // Merge metadata if needed, for now just update
      // We might need to fetch existing doc to merge, but let's see if we can just patch
      // The schema has metadata as an object.
      // If we want to merge, we need to read first. 
      // For simplicity in this alias, let's just patch what we have.
      // But wait, the python client sends "metadata".
      // Let's check schema. metadata is v.object({...}).
      // If we patch metadata, it replaces the object.
      // We probably want to merge.
      
      const doc = await ctx.db.get(args.documentId);
      if (doc && doc.metadata) {
        updates.metadata = { ...doc.metadata, ...args.metadata };
      } else {
        updates.metadata = args.metadata;
      }
    }

    if (args.status === "completed") {
      updates.processingCompletedAt = Date.now();
    }

    await ctx.db.patch(args.documentId, updates);
    return args.documentId;
  },
});

/**
 * Update document status
 */
export const updateDocumentStatus = mutation({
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
    await ctx.db.patch(args.documentId, {
      status: args.status,
      error: args.error,
    });

    return args.documentId;
  },
});

/**
 * Update document storage ID after upload
 */
export const updateDocumentStorage = mutation({
  args: {
    documentId: v.id("documents"),
    storageId: v.string(),
  },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.documentId, {
      storageId: args.storageId,
      status: "processing",
    });

    return args.documentId;
  },
});

/**
 * Delete a document and all its related data
 */
export const deleteDocument = mutation({
  args: {
    documentId: v.id("documents"),
    skipAIServiceCleanup: v.optional(v.boolean()),  // Set to true when called from AI service
  },
  handler: async (ctx, args) => {
    // First, verify the document exists
    const doc = await ctx.db.get(args.documentId);
    if (!doc) {
      // Document already deleted or doesn't exist - not an error
      console.log(`Document ${args.documentId} not found, may already be deleted`);
      return { success: true, message: "Document not found" };
    }

    // Store the document ID as a string before deletion for AI service cleanup
    const documentIdString = args.documentId as string;

    // Delete all chunks associated with this document
    const chunks = await ctx.db
      .query("chunks")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    for (const chunk of chunks) {
      await ctx.db.delete(chunk._id);
    }

    // Delete all entities associated with this document
    const entities = await ctx.db
      .query("entities")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    for (const entity of entities) {
      await ctx.db.delete(entity._id);
    }

    // Delete all citations associated with this document
    const citations = await ctx.db
      .query("citations")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    for (const citation of citations) {
      await ctx.db.delete(citation._id);
    }

    // Delete all jobs associated with this document
    const jobs = await ctx.db
      .query("jobs")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    for (const job of jobs) {
      await ctx.db.delete(job._id);
    }

    // Finally, delete the document itself
    await ctx.db.delete(args.documentId);

    // Schedule cleanup of AI service data (Neo4j graph nodes)
    // Skip if this deletion was triggered by the AI service to avoid circular calls
    if (!args.skipAIServiceCleanup) {
      // Schedule cleanup with a slight delay to ensure transaction commits fully
      await ctx.scheduler.runAfter(100, internal.actions.deleteFromAIService, {
        documentId: documentIdString,
      });
    }

    return { success: true };
  },
});

/**
 * Get all documents for a user
 */
export const getUserDocuments = query({
  args: {
    userId: v.string(),
  },
  handler: async (ctx, args) => {
    const userId = ctx.db.normalizeId("users", args.userId);
    if (!userId) return [];
    const documents = await ctx.db
      .query("documents")
      .withIndex("by_user", (q) => q.eq("userId", userId))
      .order("desc")
      .collect();

    return documents;
  },
});

/**
 * Get all documents for a workspace
 */
export const getWorkspaceDocuments = query({
  args: {
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx, args) => {
    const documents = await ctx.db
      .query("documents")
      .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId))
      .order("desc")
      .collect();

    return documents;
  },
});

/**
 * Get documents by status for a user
 */
export const getUserDocumentsByStatus = query({
  args: {
    userId: v.string(),
    status: v.union(
      v.literal("uploading"),
      v.literal("processing"),
      v.literal("completed"),
      v.literal("failed")
    ),
  },
  handler: async (ctx, args) => {
    const userId = ctx.db.normalizeId("users", args.userId);
    if (!userId) return [];
    const documents = await ctx.db
      .query("documents")
      .withIndex("by_user_and_status", (q) =>
        q.eq("userId", userId).eq("status", args.status)
      )
      .order("desc")
      .collect();

    return documents;
  },
});

/**
 * Get workspace documents by status
 */
export const getWorkspaceDocumentsByStatus = query({
  args: {
    workspaceId: v.id("workspaces"),
    status: v.union(
      v.literal("uploading"),
      v.literal("processing"),
      v.literal("completed"),
      v.literal("failed")
    ),
  },
  handler: async (ctx, args) => {
    const documents = await ctx.db
      .query("documents")
      .withIndex("by_workspace_and_status", (q) =>
        q.eq("workspaceId", args.workspaceId).eq("status", args.status)
      )
      .order("desc")
      .collect();

    return documents;
  },
});

/**
 * Get a single document by ID
 */
export const getDocument = query({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    const document = await ctx.db.get(args.documentId);
    return document;
  },
});

/**
 * Get document with its chunks
 */
export const getDocumentWithChunks = query({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    const document = await ctx.db.get(args.documentId);

    if (!document) {
      return null;
    }

    const chunks = await ctx.db
      .query("chunks")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .order("asc")
      .collect();

    return {
      ...document,
      chunks,
    };
  },
});

/**
 * Get document statistics
 */
export const getDocumentStats = query({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    const document = await ctx.db.get(args.documentId);

    if (!document) {
      return null;
    }

    const chunks = await ctx.db
      .query("chunks")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    const entities = await ctx.db
      .query("entities")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    const citations = await ctx.db
      .query("citations")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    return {
      document,
      chunkCount: chunks.length,
      entityCount: entities.length,
      citationCount: citations.length,
    };
  },
});

/**
 * Search documents by filename
 */
export const searchDocuments = query({
  args: {
    userId: v.string(),
    workspaceId: v.optional(v.id("workspaces")),
    searchTerm: v.string(),
  },
  handler: async (ctx, args) => {
    const userId = ctx.db.normalizeId("users", args.userId);
    if (!userId) return [];
    
    const allDocuments = args.workspaceId
      ? await ctx.db
          .query("documents")
          .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId))
          .collect()
      : await ctx.db
          .query("documents")
          .withIndex("by_user", (q) => q.eq("userId", userId))
          .collect();

    // Simple client-side filtering (for more advanced search, use full-text search)
    const filtered = allDocuments.filter(
      (doc) =>
        doc.filename.toLowerCase().includes(args.searchTerm.toLowerCase()) ||
        (doc.tags && doc.tags.some((tag) => tag.toLowerCase().includes(args.searchTerm.toLowerCase())))
    );

    return filtered;
  },
});
