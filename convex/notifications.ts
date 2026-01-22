/**
 * Notification Functions
 * 
 * Handles user notifications - creation, retrieval, marking as read, and cleanup.
 */

import { v } from "convex/values";
import { query, mutation, internalMutation } from "./_generated/server";
import { Id } from "./_generated/dataModel";

// ============================================================================
// NOTIFICATION QUERIES
// ============================================================================

/**
 * Get notifications for a user.
 * Returns most recent notifications, optionally filtered by read status.
 */
export const getUserNotifications = query({
  args: {
    userId: v.id("users"),
    limit: v.optional(v.number()),
    unreadOnly: v.optional(v.boolean()),
  },
  handler: async (ctx, args) => {
    const limit = args.limit ?? 20;

    let query = ctx.db
      .query("notifications")
      .withIndex("by_user", (q) => q.eq("userId", args.userId))
      .order("desc");

    if (args.unreadOnly) {
      query = ctx.db
        .query("notifications")
        .withIndex("by_user_and_read", (q) =>
          q.eq("userId", args.userId).eq("isRead", false)
        )
        .order("desc");
    }

    const notifications = await query.take(limit);

    return notifications.map((n) => ({
      id: n._id,
      type: n.type,
      title: n.title,
      message: n.message,
      link: n.link,
      isRead: n.isRead,
      createdAt: n.createdAt,
      readAt: n.readAt,
    }));
  },
});

/**
 * Get unread notification count for a user.
 */
export const getUnreadCount = query({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const notifications = await ctx.db
      .query("notifications")
      .withIndex("by_user_and_read", (q) =>
        q.eq("userId", args.userId).eq("isRead", false)
      )
      .collect();

    return notifications.length;
  },
});

// ============================================================================
// NOTIFICATION MUTATIONS
// ============================================================================

/**
 * Create a new notification.
 */
export const createNotification = mutation({
  args: {
    userId: v.id("users"),
    type: v.string(),
    title: v.string(),
    message: v.string(),
    link: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const notificationId = await ctx.db.insert("notifications", {
      userId: args.userId,
      type: args.type,
      title: args.title,
      message: args.message,
      link: args.link,
      isRead: false,
      createdAt: Date.now(),
    });

    return notificationId;
  },
});

/**
 * Mark a notification as read.
 */
export const markAsRead = mutation({
  args: {
    notificationId: v.id("notifications"),
  },
  handler: async (ctx, args) => {
    const notification = await ctx.db.get(args.notificationId);
    if (!notification) {
      throw new Error("Notification not found");
    }

    await ctx.db.patch(args.notificationId, {
      isRead: true,
      readAt: Date.now(),
    });

    return { success: true };
  },
});

/**
 * Mark all notifications as read for a user.
 */
export const markAllAsRead = mutation({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const unreadNotifications = await ctx.db
      .query("notifications")
      .withIndex("by_user_and_read", (q) =>
        q.eq("userId", args.userId).eq("isRead", false)
      )
      .collect();

    for (const notification of unreadNotifications) {
      await ctx.db.patch(notification._id, {
        isRead: true,
        readAt: Date.now(),
      });
    }

    return { count: unreadNotifications.length };
  },
});

/**
 * Delete a notification.
 */
export const deleteNotification = mutation({
  args: {
    notificationId: v.id("notifications"),
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const notification = await ctx.db.get(args.notificationId);
    if (!notification) {
      throw new Error("Notification not found");
    }

    // Verify ownership
    if (notification.userId !== args.userId) {
      throw new Error("Unauthorized");
    }

    await ctx.db.delete(args.notificationId);
    return { success: true };
  },
});

/**
 * Delete all read notifications for a user.
 */
export const clearReadNotifications = mutation({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const readNotifications = await ctx.db
      .query("notifications")
      .withIndex("by_user_and_read", (q) =>
        q.eq("userId", args.userId).eq("isRead", true)
      )
      .collect();

    for (const notification of readNotifications) {
      await ctx.db.delete(notification._id);
    }

    return { count: readNotifications.length };
  },
});

// ============================================================================
// INTERNAL MUTATIONS (for system-generated notifications)
// ============================================================================

/**
 * Create notification when document processing completes.
 */
export const onDocumentProcessed = internalMutation({
  args: {
    userId: v.id("users"),
    documentId: v.id("documents"),
    filename: v.string(),
    success: v.boolean(),
    error: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    if (args.success) {
      await ctx.db.insert("notifications", {
        userId: args.userId,
        type: "document_processed",
        title: "Document Processed",
        message: `"${args.filename}" has been processed successfully.`,
        link: `/documents/${args.documentId}`,
        isRead: false,
        createdAt: Date.now(),
      });
    } else {
      await ctx.db.insert("notifications", {
        userId: args.userId,
        type: "document_failed",
        title: "Processing Failed",
        message: `Failed to process "${args.filename}": ${args.error || "Unknown error"}`,
        link: `/documents/${args.documentId}`,
        isRead: false,
        createdAt: Date.now(),
      });
    }
  },
});

/**
 * Create notification for quota warnings.
 */
export const onQuotaWarning = internalMutation({
  args: {
    userId: v.id("users"),
    resourceType: v.string(),
    percentUsed: v.number(),
  },
  handler: async (ctx, args) => {
    await ctx.db.insert("notifications", {
      userId: args.userId,
      type: "quota_warning",
      title: "Usage Warning",
      message: `You've used ${args.percentUsed}% of your ${args.resourceType} quota.`,
      link: "/settings/billing",
      isRead: false,
      createdAt: Date.now(),
    });
  },
});

/**
 * Cleanup old notifications (can be run via cron).
 */
export const cleanupOldNotifications = internalMutation({
  args: {
    olderThanDays: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const days = args.olderThanDays ?? 30;
    const cutoff = Date.now() - days * 24 * 60 * 60 * 1000;

    const oldNotifications = await ctx.db
      .query("notifications")
      .withIndex("by_created_at")
      .filter((q) => q.lt(q.field("createdAt"), cutoff))
      .collect();

    // Only delete read notifications that are old
    const toDelete = oldNotifications.filter((n) => n.isRead);

    for (const notification of toDelete) {
      await ctx.db.delete(notification._id);
    }

    return { deleted: toDelete.length };
  },
});
