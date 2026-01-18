/**
 * Workspace Management Functions
 * 
 * Handles workspace access control and user role management.
 */

import { v } from "convex/values";
import { query, mutation } from "./_generated/server";
import type { Doc } from "./_generated/dataModel";

/**
 * Get a user's role in a workspace.
 * 
 * Called by the Python AI service for authorization checks.
 * 
 * @param userId - User ID
 * @param workspaceId - Workspace ID
 * @returns User's role ("viewer", "member", "admin", "owner") or null if not a member
 */
export const getUserRole = query({
  args: {
    userId: v.id("users"),
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx, args) => {
    // Get the workspace
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      return null;
    }

    // Check if user is the owner
    if (workspace.ownerId === args.userId) {
      return "owner";
    }

    // Get the user
    const user = await ctx.db.get(args.userId);
    if (!user) {
      return null;
    }

    // Check if user is in the workspace
    if (user.workspaceId !== args.workspaceId) {
      return null;
    }

    // Return user's role
    // For simplicity, we use the user.role field
    // In a more complex system, you might have a separate workspaceMembers table
    return user.role === "admin" ? "admin" : "member";
  },
});

/**
 * Get the current workspace for a user.
 */
export const getCurrent = query({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const user = await ctx.db.get(args.userId);
    if (!user || !user.workspaceId) {
      return null;
    }

    return await ctx.db.get(user.workspaceId);
  },
});

/**
 * List all members of a workspace.
 */
export const getMembers = query({
  args: {
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx, args) => {
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    const members = await ctx.db
      .query("users")
      .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId))
      .collect();

    return members.map((member) => ({
      id: member._id,
      name: member.name,
      email: member.email,
      role: member.role,
      avatarUrl: member.avatarUrl,
      isOwner: member._id === workspace.ownerId,
    }));
  },
});

/**
 * Update workspace settings.
 */
export const update = mutation({
  args: {
    workspaceId: v.id("workspaces"),
    userId: v.id("users"),
    name: v.optional(v.string()),
    settings: v.optional(
      v.object({
        allowPublicSharing: v.optional(v.boolean()),
        defaultRetentionDays: v.optional(v.number()),
        maxUploadSizeMB: v.optional(v.number()),
      })
    ),
  },
  handler: async (ctx, args) => {
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Check permissions - only owner or admin can update
    const user = await ctx.db.get(args.userId);
    if (!user) {
      throw new Error("User not found");
    }

    const isOwner = workspace.ownerId === args.userId;
    const isAdmin = user.role === "admin";

    if (!isOwner && !isAdmin) {
      throw new Error("Unauthorized: Only workspace owners and admins can update settings");
    }

    // Update workspace
    const updates: Partial<Doc<"workspaces">> = {};
    if (args.name) updates.name = args.name;
    if (args.settings) updates.settings = args.settings;

    await ctx.db.patch(args.workspaceId, updates);

    return { success: true };
  },
});

/**
 * Create a new workspace.
 */
export const create = mutation({
  args: {
    name: v.string(),
    slug: v.string(),
    ownerId: v.id("users"),
  },
  handler: async (ctx, args) => {
    // Check if slug is already taken
    const existing = await ctx.db
      .query("workspaces")
      .withIndex("by_slug", (q) => q.eq("slug", args.slug))
      .first();

    if (existing) {
      throw new Error("Workspace slug already taken");
    }

    // Create workspace
    const workspaceId = await ctx.db.insert("workspaces", {
      name: args.name,
      slug: args.slug,
      ownerId: args.ownerId,
      plan: "free",
      createdAt: Date.now(),
    });

    // Update user's workspace
    await ctx.db.patch(args.ownerId, {
      workspaceId: workspaceId,
    });

    return workspaceId;
  },
});

/**
 * Delete a workspace.
 * Only the owner can delete a workspace.
 */
export const deleteWorkspace = mutation({
  args: {
    workspaceId: v.id("workspaces"),
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Only owner can delete
    if (workspace.ownerId !== args.userId) {
      throw new Error("Unauthorized: Only workspace owner can delete");
    }

    // TODO: Delete all associated data (documents, chunks, entities, etc.)
    // For now, just delete the workspace
    await ctx.db.delete(args.workspaceId);

    return { success: true };
  },
});

// ============================================================================
// TEAM MEMBER MANAGEMENT
// ============================================================================

/**
 * Update a team member's role.
 * Only owner can change roles.
 */
export const updateMemberRole = mutation({
  args: {
    workspaceId: v.id("workspaces"),
    requestingUserId: v.id("users"),
    targetUserId: v.id("users"),
    newRole: v.union(v.literal("user"), v.literal("admin")),
  },
  handler: async (ctx, args) => {
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Only owner can change roles
    if (workspace.ownerId !== args.requestingUserId) {
      throw new Error("Only the workspace owner can change member roles");
    }

    // Cannot change owner's role
    if (args.targetUserId === workspace.ownerId) {
      throw new Error("Cannot change the owner's role");
    }

    // Verify target user is in the workspace
    const targetUser = await ctx.db.get(args.targetUserId);
    if (!targetUser || targetUser.workspaceId !== args.workspaceId) {
      throw new Error("User is not a member of this workspace");
    }

    // Update the role
    await ctx.db.patch(args.targetUserId, {
      role: args.newRole,
    });

    return { success: true };
  },
});

/**
 * Remove a member from the workspace.
 * Owner and admins can remove members. Owner cannot be removed.
 */
export const removeMember = mutation({
  args: {
    workspaceId: v.id("workspaces"),
    requestingUserId: v.id("users"),
    targetUserId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Cannot remove owner
    if (args.targetUserId === workspace.ownerId) {
      throw new Error("Cannot remove the workspace owner");
    }

    // Check permissions
    const requestingUser = await ctx.db.get(args.requestingUserId);
    if (!requestingUser) {
      throw new Error("Requesting user not found");
    }

    const isOwner = workspace.ownerId === args.requestingUserId;
    const isAdmin = requestingUser.role === "admin";
    const isSelf = args.requestingUserId === args.targetUserId;

    if (!isOwner && !isAdmin && !isSelf) {
      throw new Error("You don't have permission to remove this member");
    }

    // Verify target user is in the workspace
    const targetUser = await ctx.db.get(args.targetUserId);
    if (!targetUser || targetUser.workspaceId !== args.workspaceId) {
      throw new Error("User is not a member of this workspace");
    }

    // Admins cannot remove other admins (only owner can)
    if (isAdmin && !isOwner && targetUser.role === "admin") {
      throw new Error("Admins cannot remove other admins");
    }

    // Remove user from workspace (set workspaceId to undefined)
    await ctx.db.patch(args.targetUserId, {
      workspaceId: undefined,
      role: "user", // Reset role to default
    });

    // Create notification for the removed user
    await ctx.db.insert("notifications", {
      userId: args.targetUserId,
      type: "removed_from_workspace",
      title: "Removed from Workspace",
      message: `You have been removed from ${workspace.name}`,
      isRead: false,
      createdAt: Date.now(),
    });

    return { success: true };
  },
});

/**
 * Transfer workspace ownership to another member.
 */
export const transferOwnership = mutation({
  args: {
    workspaceId: v.id("workspaces"),
    currentOwnerId: v.id("users"),
    newOwnerId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Verify current owner
    if (workspace.ownerId !== args.currentOwnerId) {
      throw new Error("Only the current owner can transfer ownership");
    }

    // Verify new owner is a member
    const newOwner = await ctx.db.get(args.newOwnerId);
    if (!newOwner || newOwner.workspaceId !== args.workspaceId) {
      throw new Error("New owner must be a member of the workspace");
    }

    // Transfer ownership
    await ctx.db.patch(args.workspaceId, {
      ownerId: args.newOwnerId,
    });

    // Update roles
    await ctx.db.patch(args.newOwnerId, {
      role: "owner",
    });
    await ctx.db.patch(args.currentOwnerId, {
      role: "admin", // Demote previous owner to admin
    });

    // Notify both users
    await ctx.db.insert("notifications", {
      userId: args.newOwnerId,
      type: "ownership_transferred",
      title: "Workspace Ownership",
      message: `You are now the owner of ${workspace.name}`,
      isRead: false,
      createdAt: Date.now(),
    });

    await ctx.db.insert("notifications", {
      userId: args.currentOwnerId,
      type: "ownership_transferred",
      title: "Ownership Transferred",
      message: `You have transferred ownership of ${workspace.name}`,
      isRead: false,
      createdAt: Date.now(),
    });

    return { success: true };
  },
});

/**
 * Leave a workspace (for non-owners).
 */
export const leaveWorkspace = mutation({
  args: {
    workspaceId: v.id("workspaces"),
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Owner cannot leave - must transfer ownership first
    if (workspace.ownerId === args.userId) {
      throw new Error("Owners cannot leave. Transfer ownership first.");
    }

    // Verify user is in workspace
    const user = await ctx.db.get(args.userId);
    if (!user || user.workspaceId !== args.workspaceId) {
      throw new Error("You are not a member of this workspace");
    }

    // Remove from workspace
    await ctx.db.patch(args.userId, {
      workspaceId: undefined,
      role: "user",
    });

    return { success: true };
  },
});
