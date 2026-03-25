import { v } from "convex/values";
import { mutation, query } from "./_generated/server";

// ============================================================================
// ADMIN FUNCTIONS
// ============================================================================

/**
 * Get system-wide statistics (admin only)
 */
export const getSystemStats = query({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx: any, args: any) => {
    // Check if user is admin
    const user = await ctx.db.get(args.userId);
    if (!user || (user.role !== "admin" && user.role !== "owner")) {
      throw new Error("Unauthorized");
    }

    const users = await ctx.db.query("users").collect();
    const workspaces = await ctx.db.query("workspaces").collect();
    const documents = await ctx.db.query("documents").collect();
    const queries = await ctx.db.query("queries").collect();
    const jobs = await ctx.db.query("jobs").collect();

    const totalStorage = documents.reduce(
      (sum: any, doc: any) => sum + (doc.metadata.size || 0),
      0
    );

    const activeUsers = users.filter(
      (u: any) => u.isActive && u.lastLoginAt && u.lastLoginAt > Date.now() - 30 * 24 * 60 * 60 * 1000
    ).length;

    return {
      totalUsers: users.length,
      activeUsers,
      totalWorkspaces: workspaces.length,
      totalDocuments: documents.length,
      completedDocuments: documents.filter((d: any) => d.status === "completed")
        .length,
      processingDocuments: documents.filter((d: any) => d.status === "processing")
        .length,
      failedDocuments: documents.filter((d: any) => d.status === "failed").length,
      totalQueries: queries.length,
      completedQueries: queries.filter((q: any) => q.status === "completed").length,
      totalJobs: jobs.length,
      activeJobs: jobs.filter((j: any) => j.status === "running" || j.status === "pending")
        .length,
      totalStorageBytes: totalStorage,
      totalStorageGB: Math.round((totalStorage / (1024 * 1024 * 1024)) * 100) / 100,
    };
  },
});

/**
 * Get user list with details (admin only)
 */
export const getAllUsers = query({
  args: {
    adminUserId: v.id("users"),
    limit: v.optional(v.number()),
  },
  handler: async (ctx: any, args: any) => {
    // Check if admin
    const admin = await ctx.db.get(args.adminUserId);
    if (!admin || (admin.role !== "admin" && admin.role !== "owner")) {
      throw new Error("Unauthorized");
    }

    const limit = args.limit ?? 100;
    const users = await ctx.db.query("users").order("desc").take(limit);

    // Get document counts for each user
    const usersWithStats = await Promise.all(
      users.map(async (user: any) => {
        const documents = await ctx.db
          .query("documents")
          .withIndex("by_user", (q: any) => q.eq("userId", user._id))
          .collect();

        const queries = await ctx.db
          .query("queries")
          .withIndex("by_user", (q: any) => q.eq("userId", user._id))
          .collect();

        return {
          ...user,
          documentCount: documents.length,
          queryCount: queries.length,
          storageUsed: documents.reduce((sum: any, d: any) => sum + (d.metadata.size || 0), 0),
        };
      })
    );

    return usersWithStats;
  },
});

/**
 * Update user role (admin only)
 */
export const updateUserRole = mutation({
  args: {
    adminUserId: v.id("users"),
    targetUserId: v.id("users"),
    newRole: v.union(v.literal("user"), v.literal("admin"), v.literal("owner")),
  },
  handler: async (ctx: any, args: any) => {
    // Check if admin
    const admin = await ctx.db.get(args.adminUserId);
    if (!admin || (admin.role !== "admin" && admin.role !== "owner")) {
      throw new Error("Unauthorized");
    }

    await ctx.db.patch(args.targetUserId, {
      role: args.newRole,
    });

    return { success: true };
  },
});

// ============================================================================
// DATA EXPORT & BACKUP
// ============================================================================

/**
 * Export user data to JSON
 */
export const exportUserData = query({
  args: {
    userId: v.id("users"),
    includeDocuments: v.optional(v.boolean()),
    includeQueries: v.optional(v.boolean()),
    includeEntities: v.optional(v.boolean()),
  },
  handler: async (ctx: any, args: any) => {
    const user = await ctx.db.get(args.userId);
    if (!user) {
      throw new Error("User not found");
    }

    const exportData: any = {
      user: {
        email: user.email,
        name: user.name,
        createdAt: user.createdAt,
        role: user.role,
      },
      exportedAt: Date.now(),
    };

    if (args.includeDocuments !== false) {
      const documents = await ctx.db
        .query("documents")
        .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
        .collect();

      exportData.documents = documents.map((doc: any) => ({
        filename: doc.filename,
        fileType: doc.fileType,
        uploadedAt: doc.uploadedAt,
        status: doc.status,
        metadata: doc.metadata,
      }));
    }

    if (args.includeQueries !== false) {
      const queries = await ctx.db
        .query("queries")
        .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
        .collect();

      exportData.queries = queries.map((q: any) => ({
        question: q.question,
        answer: q.answer,
        createdAt: q.createdAt,
        status: q.status,
      }));
    }

    if (args.includeEntities) {
      const documents = await ctx.db
        .query("documents")
        .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
        .collect();

      const entities = [];
      for (const doc of documents) {
        const docEntities = await ctx.db
          .query("entities")
          .withIndex("by_document", (q: any) => q.eq("documentId", doc._id))
          .collect();

        entities.push(...docEntities);
      }

      exportData.entities = entities.map((e) => ({
        name: e.name,
        entityType: e.entityType,
        metadata: e.metadata,
      }));
    }

    return exportData;
  },
});

/**
 * Export workspace data
 */
export const exportWorkspaceData = query({
  args: {
    workspaceId: v.id("workspaces"),
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Check if user is workspace owner
    const user = await ctx.db.get(args.userId);
    if (!user || user.workspaceId !== args.workspaceId) {
      throw new Error("Unauthorized");
    }

    const documents = await ctx.db
      .query("documents")
      .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId))
      .collect();

    const queries = await ctx.db
      .query("queries")
      .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId))
      .collect();

    const members = await ctx.db
      .query("users")
      .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId))
      .collect();

    return {
      workspace: {
        name: workspace.name,
        slug: workspace.slug,
        plan: workspace.plan,
        createdAt: workspace.createdAt,
      },
      members: members.map((m) => ({
        email: m.email,
        name: m.name,
        role: m.role,
      })),
      documents: documents.map((doc) => ({
        filename: doc.filename,
        fileType: doc.fileType,
        uploadedAt: doc.uploadedAt,
        status: doc.status,
      })),
      queries: queries.map((q) => ({
        question: q.question,
        answer: q.answer,
        createdAt: q.createdAt,
      })),
      exportedAt: Date.now(),
    };
  },
});

// ============================================================================
// NOTIFICATIONS & ACTIVITY
// ============================================================================

/**
 * Create notification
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
    return await ctx.db.insert("notifications", {
      userId: args.userId,
      type: args.type,
      title: args.title,
      message: args.message,
      link: args.link,
      isRead: false,
      createdAt: Date.now(),
    });
  },
});

/**
 * Get user notifications
 */
export const getUserNotifications = query({
  args: {
    userId: v.id("users"),
    unreadOnly: v.optional(v.boolean()),
  },
  handler: async (ctx, args) => {
    if (args.unreadOnly) {
      return await ctx.db
        .query("notifications")
        .withIndex("by_user_and_read", (q) =>
          q.eq("userId", args.userId).eq("isRead", false)
        )
        .order("desc")
        .collect();
    }

    return await ctx.db
      .query("notifications")
      .withIndex("by_user", (q) => q.eq("userId", args.userId))
      .order("desc")
      .take(50);
  },
});

/**
 * Mark notification as read
 */
export const markNotificationRead = mutation({
  args: {
    notificationId: v.id("notifications"),
  },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.notificationId, {
      isRead: true,
      readAt: Date.now(),
    });

    return { success: true };
  },
});

/**
 * Mark all notifications as read
 */
export const markAllNotificationsRead = mutation({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const unread = await ctx.db
      .query("notifications")
      .withIndex("by_user_and_read", (q) =>
        q.eq("userId", args.userId).eq("isRead", false)
      )
      .collect();

    const now = Date.now();
    for (const notification of unread) {
      await ctx.db.patch(notification._id, {
        isRead: true,
        readAt: now,
      });
    }

    return { count: unread.length };
  },
});

/**
 * Log activity
 */
export const logActivity = mutation({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    action: v.string(),
    resourceType: v.optional(v.string()),
    resourceId: v.optional(v.string()),
    metadata: v.optional(v.any()),
    ipAddress: v.optional(v.string()),
    userAgent: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    return await ctx.db.insert("activityLog", {
      ...args,
      timestamp: Date.now(),
    });
  },
});

/**
 * Get activity log
 */
export const getActivityLog = query({
  args: {
    userId: v.optional(v.id("users")),
    workspaceId: v.optional(v.id("workspaces")),
    action: v.optional(v.string()),
    limit: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const limit = args.limit ?? 100;

    let query;
    if (args.userId) {
      query = ctx.db
        .query("activityLog")
        .withIndex("by_user", (q: any) => q.eq("userId", args.userId));
    } else if (args.workspaceId) {
      query = ctx.db
        .query("activityLog")
        .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId));
    } else {
      query = ctx.db.query("activityLog");
    }

    const logs = await query.order("desc").take(limit);

    if (args.action) {
      return logs.filter((log) => log.action === args.action);
    }

    return logs;
  },
});

// ============================================================================
// NUCLEAR OPTIONS - DATA WIPE
// ============================================================================

/**
 * ⚠️ DANGER: WIPE ALL DATA - NO RECOVERY
 * Deletes all data from all tables instantly.
 * Use with extreme caution - this is irreversible!
 * No auth checks - admin only operation
 */
//npx convex run admin:wipeAllData

export const wipeAllData = mutation({
  args: {},
  handler: async (ctx: any) => {
    const startTime = Date.now();
    
    // List of all tables to wipe (excluding auth tables which should be preserved)
    const tablesToWipe = [
      "workspaces",
      "apiKeys",
      "userLLMPreferences",
      "usage",
      "quotas",
      "documents",
      "chunks",
      "entities",
      "citations",
      "jobs",
      "queries",
      "queryCache",
      "graphNodes",
      "graphEdges",
      "invitations",
      "shares",
      "activityLog",
      "notifications",
      "webhooks",
      "users", // Last - wipe users after everything else
    ];

    let totalDeleted = 0;

    for (const tableName of tablesToWipe) {
      try {
        const records = await ctx.db.query(tableName).collect();
        
        // Delete all records in this table
        for (const record of records) {
          await ctx.db.delete(record._id);
          totalDeleted++;
        }
        
        console.log(`✓ Wiped ${tableName}: ${records.length} records deleted`);
      } catch (error) {
        console.error(`✗ Error wiping ${tableName}:`, error);
        throw new Error(`Failed to wipe ${tableName}: ${error}`);
      }
    }

    const duration = Date.now() - startTime;

    return {
      success: true,
      message: "🔥 ALL DATA WIPED",
      totalRecordsDeleted: totalDeleted,
      tablesCleared: tablesToWipe.length,
      durationMs: duration,
      timestamp: new Date().toISOString(),
    };
  },
});
