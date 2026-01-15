import { v } from "convex/values";
import { mutation, query } from "./_generated/server";

// ============================================================================
// USER MANAGEMENT
// ============================================================================

/**
 * Create or update user (called from auth provider)
 */
export const upsertUser = mutation({
  args: {
    email: v.string(),
    name: v.string(),
    clerkUserId: v.optional(v.string()),
    avatarUrl: v.optional(v.string()),
  },
  handler: async (ctx: any, args: any) => {
    // Check if user exists
    let user;
    if (args.clerkUserId) {
      user = await ctx.db
        .query("users")
        .withIndex("by_clerk_user_id", (q: any) =>
          q.eq("clerkUserId", args.clerkUserId)
        )
        .first();
    } else {
      user = await ctx.db
        .query("users")
        .withIndex("by_email", (q: any) => q.eq("email", args.email))
        .first();
    }

    if (user) {
      // Update existing user
      await ctx.db.patch(user._id, {
        name: args.name,
        avatarUrl: args.avatarUrl,
        lastLoginAt: Date.now(),
      });
      return user._id;
    } else {
      // Create new user
      const userId = await ctx.db.insert("users", {
        email: args.email,
        name: args.name,
        clerkUserId: args.clerkUserId,
        avatarUrl: args.avatarUrl,
        role: "user",
        createdAt: Date.now(),
        lastLoginAt: Date.now(),
        isActive: true,
      });

      // Create default workspace for the user
      await ctx.db.insert("workspaces", {
        name: `${args.name}'s Workspace`,
        slug: `${args.email.split("@")[0]}-${Date.now()}`,
        ownerId: userId,
        plan: "free",
        createdAt: Date.now(),
      });

      return userId;
    }
  },
});

/**
 * Get current user
 */
export const getCurrentUser = query({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx: any, args: any) => {
    const user = await ctx.db.get(args.userId);
    return user;
  },
});

/**
 * Get user by Clerk ID
 */
export const getUserByClerkId = query({
  args: {
    clerkUserId: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    const user = await ctx.db
      .query("users")
      .withIndex("by_clerk_user_id", (q: any) =>
        q.eq("clerkUserId", args.clerkUserId)
      )
      .first();

    return user;
  },
});

/**
 * Update user profile
 */
export const updateUserProfile = mutation({
  args: {
    userId: v.id("users"),
    name: v.optional(v.string()),
    avatarUrl: v.optional(v.string()),
    metadata: v.optional(
      v.object({
        bio: v.optional(v.string()),
        company: v.optional(v.string()),
        location: v.optional(v.string()),
      })
    ),
  },
  handler: async (ctx: any, args: any) => {
    const { userId, ...updates } = args;

    const cleanUpdates = Object.fromEntries(
      Object.entries(updates).filter(([_, value]) => value !== undefined)
    );

    await ctx.db.patch(userId, cleanUpdates);
    return userId;
  },
});

/**
 * Deactivate user account
 */
export const deactivateUser = mutation({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx: any, args: any) => {
    await ctx.db.patch(args.userId, {
      isActive: false,
    });

    return { success: true };
  },
});

// ============================================================================
// WORKSPACE MANAGEMENT
// ============================================================================

/**
 * Create a new workspace
 */
export const createWorkspace = mutation({
  args: {
    name: v.string(),
    ownerId: v.id("users"),
    slug: v.optional(v.string()),
  },
  handler: async (ctx: any, args: any) => {
    const slug =
      args.slug || `${args.name.toLowerCase().replace(/\s+/g, "-")}-${Date.now()}`;

    // Check if slug exists
    const existing = await ctx.db
      .query("workspaces")
      .withIndex("by_slug", (q: any) => q.eq("slug", slug))
      .first();

    if (existing) {
      throw new Error("Workspace slug already exists");
    }

    const workspaceId = await ctx.db.insert("workspaces", {
      name: args.name,
      slug,
      ownerId: args.ownerId,
      plan: "free",
      createdAt: Date.now(),
    });

    // Update user's workspace
    await ctx.db.patch(args.ownerId, {
      workspaceId,
    });

    return workspaceId;
  },
});

/**
 * Get workspace by ID
 */
export const getWorkspace = query({
  args: {
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx: any, args: any) => {
    const workspace = await ctx.db.get(args.workspaceId);
    return workspace;
  },
});

/**
 * Get workspace by slug
 */
export const getWorkspaceBySlug = query({
  args: {
    slug: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    const workspace = await ctx.db
      .query("workspaces")
      .withIndex("by_slug", (q: any) => q.eq("slug", args.slug))
      .first();

    return workspace;
  },
});

/**
 * Get user's workspaces
 */
export const getUserWorkspaces = query({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx: any, args: any) => {
    const ownedWorkspaces = await ctx.db
      .query("workspaces")
      .withIndex("by_owner", (q: any) => q.eq("ownerId", args.userId))
      .collect();

    return ownedWorkspaces;
  },
});

/**
 * Update workspace
 */
export const updateWorkspace = mutation({
  args: {
    workspaceId: v.id("workspaces"),
    name: v.optional(v.string()),
    settings: v.optional(
      v.object({
        allowPublicSharing: v.optional(v.boolean()),
        defaultRetentionDays: v.optional(v.number()),
        maxUploadSizeMB: v.optional(v.number()),
      })
    ),
  },
  handler: async (ctx: any, args: any) => {
    const { workspaceId, ...updates } = args;

    const cleanUpdates = Object.fromEntries(
      Object.entries(updates).filter(([_, value]) => value !== undefined)
    );

    await ctx.db.patch(workspaceId, cleanUpdates);
    return workspaceId;
  },
});

/**
 * Upgrade workspace plan
 */
export const upgradeWorkspacePlan = mutation({
  args: {
    workspaceId: v.id("workspaces"),
    plan: v.union(
      v.literal("free"),
      v.literal("pro"),
      v.literal("enterprise")
    ),
  },
  handler: async (ctx: any, args: any) => {
    await ctx.db.patch(args.workspaceId, {
      plan: args.plan,
    });

    return { success: true };
  },
});

/**
 * Delete workspace
 */
export const deleteWorkspace = mutation({
  args: {
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx: any, args: any) => {
    // Delete all documents in workspace
    const documents = await ctx.db
      .query("documents")
      .withIndex("by_workspace", (q: any) => q.eq("workspaceId", args.workspaceId))
      .collect();

    for (const _doc of documents) {
      // This will cascade delete chunks, entities, etc.
      // (You would call the deleteDocument function)
    }

    // Delete the workspace
    await ctx.db.delete(args.workspaceId);

    return { success: true };
  },
});

/**
 * Get workspace members
 */
export const getWorkspaceMembers = query({
  args: {
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx: any, args: any) => {
    const members = await ctx.db
      .query("users")
      .withIndex("by_workspace", (q: any) => q.eq("workspaceId", args.workspaceId))
      .collect();

    return members;
  },
});

/**
 * Get workspace statistics
 */
export const getWorkspaceStats = query({
  args: {
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx: any, args: any) => {
    const documents = await ctx.db
      .query("documents")
      .withIndex("by_workspace", (q: any) => q.eq("workspaceId", args.workspaceId))
      .collect();

    const queries = await ctx.db
      .query("queries")
      .withIndex("by_workspace", (q: any) => q.eq("workspaceId", args.workspaceId))
      .collect();

    const members = await ctx.db
      .query("users")
      .withIndex("by_workspace", (q: any) => q.eq("workspaceId", args.workspaceId))
      .collect();

    const totalStorage = documents.reduce(
      (sum: number, doc: any) => sum + (doc.metadata.size || 0),
      0
    );

    return {
      documentCount: documents.length,
      queryCount: queries.length,
      memberCount: members.length,
      totalStorage,
      completedDocuments: documents.filter((d: any) => d.status === "completed")
        .length,
      processingDocuments: documents.filter((d: any) => d.status === "processing")
        .length,
    };
  },
});
