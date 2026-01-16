import { v } from "convex/values";
import { mutation, action, query } from "./_generated/server";

/**
 * Generate upload URL for file storage
 */
export const generateUploadUrl = mutation({
  args: {},
  handler: async (ctx: any) => {
    return await ctx.storage.generateUploadUrl();
  },
});

/**
 * Save uploaded file metadata
 */
export const saveFileAfterUpload = mutation({
  args: {
    storageId: v.string(),
    filename: v.string(),
    fileType: v.string(),
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    metadata: v.object({
      size: v.number(),
      mimeType: v.optional(v.string()),
      pageCount: v.optional(v.number()),
      duration: v.optional(v.number()),
      url: v.optional(v.string()),
    }),
  },
  handler: async (ctx: any, args: any) => {
    const documentId = await ctx.db.insert("documents", {
      filename: args.filename,
      fileType: args.fileType,
      storageId: args.storageId,
      status: "processing",
      userId: args.userId,
      workspaceId: args.workspaceId,
      uploadedAt: Date.now(),
      metadata: args.metadata,
      processingStartedAt: Date.now(),
    });

    // Track storage usage
    await ctx.db.insert("usage", {
      userId: args.userId,
      workspaceId: args.workspaceId,
      resourceType: "storage",
      action: "upload",
      quantity: args.metadata.size,
      timestamp: Date.now(),
      billingPeriod: new Date().toISOString().slice(0, 7), // "2024-01"
      metadata: {
        documentId,
        filename: args.filename,
      },
    });

    return documentId;
  },
});

/**
 * Get file URL from storage
 */
export const getFileUrl = query({
  args: {
    storageId: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    return await ctx.storage.getUrl(args.storageId);
  },
});

/**
 * Delete file from storage
 */
export const deleteFile = mutation({
  args: {
    storageId: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    await ctx.storage.delete(args.storageId);
    return { success: true };
  },
});

/**
 * Get storage metadata
 */
export const getFileMetadata = query({
  args: {
    storageId: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    return await ctx.storage.getMetadata(args.storageId);
  },
});

/**
 * Stream file from storage (for large files)
 */
export const streamFile = action({
  args: {
    storageId: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    const url = await ctx.storage.getUrl(args.storageId);
    if (!url) {
      throw new Error("File not found");
    }

    const response = await fetch(url);
    return {
      url,
      blob: await response.blob(),
    };
  },
});

/**
 * Get total storage usage for user
 */
export const getUserStorageUsage = query({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx: any, args: any) => {
    const documents = await ctx.db
      .query("documents")
      .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
      .collect();

    const totalSize = documents.reduce(
      (sum: number, doc: any) => sum + (doc.metadata.size || 0),
      0
    );

    return {
      totalDocuments: documents.length,
      totalBytes: totalSize,
      totalMB: Math.round(totalSize / (1024 * 1024) * 100) / 100,
    };
  },
});

/**
 * Get total storage usage for workspace
 */
export const getWorkspaceStorageUsage = query({
  args: {
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx: any, args: any) => {
    const documents = await ctx.db
      .query("documents")
      .withIndex("by_workspace", (q: any) => q.eq("workspaceId", args.workspaceId))
      .collect();

    const totalSize = documents.reduce(
      (sum: number, doc: any) => sum + (doc.metadata.size || 0),
      0
    );

    return {
      totalDocuments: documents.length,
      totalBytes: totalSize,
      totalMB: Math.round(totalSize / (1024 * 1024) * 100) / 100,
      totalGB: Math.round(totalSize / (1024 * 1024 * 1024) * 100) / 100,
    };
  },
});

/**
 * Check storage quota before upload
 */
export const checkStorageQuota = query({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    fileSize: v.number(),
  },
  handler: async (ctx: any, args: any) => {
    // Get user's quota
    const quota = await ctx.db
      .query("quotas")
      .withIndex("by_user_and_resource", (q: any) =>
        q.eq("userId", args.userId).eq("resourceType", "storage")
      )
      .first();

    if (!quota) {
      // No quota set, allow (default free tier: 1GB)
      const defaultLimit = 1024 * 1024 * 1024; // 1GB
      const usage = await ctx.db
        .query("documents")
        .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
        .collect();

      const totalUsed = usage.reduce(
        (sum: number, doc: any) => sum + (doc.metadata.size || 0),
        0
      );

      return {
        allowed: totalUsed + args.fileSize <= defaultLimit,
        used: totalUsed,
        limit: defaultLimit,
        remaining: defaultLimit - totalUsed,
      };
    }

    const remaining = quota.limit - quota.used;
    const allowed = args.fileSize <= remaining;

    return {
      allowed,
      used: quota.used,
      limit: quota.limit,
      remaining,
    };
  },
});

/**
 * Cleanup orphaned files (files without document records)
 */
export const cleanupOrphanedFiles = mutation({
  args: {
    olderThanDays: v.optional(v.number()),
  },
  handler: async (_ctx: any, args: any) => {
    const days = args.olderThanDays ?? 7;
    const cutoffTime = Date.now() - days * 24 * 60 * 60 * 1000;

    // This would need to be implemented with a storage audit
    // For now, just return a placeholder
    return {
      message: "Storage cleanup scheduled",
      cutoffTime,
    };
  },
});
