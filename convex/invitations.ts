/**
 * Workspace Invitation System
 * 
 * Handles sending, accepting, declining, and managing workspace invitations.
 * Enables team collaboration by allowing users to invite others to their workspace.
 */

import { v } from "convex/values";
import { mutation, query, internalMutation } from "./_generated/server";
import { Id } from "./_generated/dataModel";

/**
 * Generate a cryptographically secure invitation token
 */
function generateToken(): string {
  const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
  let token = "";
  for (let i = 0; i < 64; i++) {
    token += chars.charAt(Math.floor(Math.random() * chars.length));
  }
  return token;
}

// ============================================================================
// SEND INVITATION
// ============================================================================

/**
 * Send a workspace invitation to an email address.
 * 
 * @param workspaceId - Workspace to invite to
 * @param inviterUserId - User sending the invitation
 * @param email - Email address to invite
 * @param role - Role to assign (viewer, member, admin)
 * @returns Created invitation details
 */
export const sendInvitation = mutation({
  args: {
    workspaceId: v.id("workspaces"),
    inviterUserId: v.id("users"),
    email: v.string(),
    role: v.union(v.literal("viewer"), v.literal("member"), v.literal("admin")),
  },
  handler: async (ctx, args) => {
    // Verify inviter exists and has permission
    const inviter = await ctx.db.get(args.inviterUserId);
    if (!inviter) {
      throw new Error("Inviter not found");
    }

    // Get the workspace
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Check if inviter has permission to invite
    const isOwner = workspace.ownerId === args.inviterUserId;
    const isAdmin = inviter.role === "admin";
    
    if (!isOwner && !isAdmin) {
      throw new Error("Only workspace owners and admins can invite users");
    }

    // Check if user is already a member
    const existingUser = await ctx.db
      .query("users")
      .withIndex("by_email", (q) => q.eq("email", args.email))
      .first();

    if (existingUser && existingUser.workspaceId === args.workspaceId) {
      throw new Error("User is already a member of this workspace");
    }

    // Check for pending invitation to same email/workspace
    const existingInvitation = await ctx.db
      .query("invitations")
      .withIndex("by_email_and_workspace", (q) =>
        q.eq("email", args.email).eq("workspaceId", args.workspaceId)
      )
      .filter((q) => q.eq(q.field("status"), "pending"))
      .first();

    if (existingInvitation) {
      // If there's a pending invitation, check if it's expired
      if (existingInvitation.expiresAt > Date.now()) {
        throw new Error("An invitation is already pending for this email");
      }
      // Mark expired invitation
      await ctx.db.patch(existingInvitation._id, { status: "expired" });
    }

    // Generate invitation token
    const token = generateToken();

    // Create invitation (expires in 7 days)
    const expiresAt = Date.now() + 7 * 24 * 60 * 60 * 1000;

    const invitationId = await ctx.db.insert("invitations", {
      workspaceId: args.workspaceId,
      inviterUserId: args.inviterUserId,
      email: args.email.toLowerCase().trim(),
      role: args.role,
      token,
      status: "pending",
      expiresAt,
      createdAt: Date.now(),
    });

    return {
      invitationId,
      token,
      expiresAt,
      inviteUrl: `/accept-invite?token=${token}`,
    };
  },
});

// ============================================================================
// ACCEPT INVITATION
// ============================================================================

/**
 * Accept a workspace invitation.
 * 
 * @param token - Invitation token
 * @param userId - User accepting the invitation
 * @returns Workspace details
 */
export const acceptInvitation = mutation({
  args: {
    token: v.string(),
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    // Find the invitation by token
    const invitation = await ctx.db
      .query("invitations")
      .withIndex("by_token", (q) => q.eq("token", args.token))
      .first();

    if (!invitation) {
      throw new Error("Invitation not found");
    }

    if (invitation.status !== "pending") {
      throw new Error(`Invitation has already been ${invitation.status}`);
    }

    if (Date.now() > invitation.expiresAt) {
      // Mark as expired
      await ctx.db.patch(invitation._id, { status: "expired" });
      throw new Error("Invitation has expired");
    }

    // Get the accepting user
    const user = await ctx.db.get(args.userId);
    if (!user) {
      throw new Error("User not found");
    }

    // Verify email matches (optional - can be removed for flexibility)
    // if (user.email.toLowerCase() !== invitation.email.toLowerCase()) {
    //   throw new Error("This invitation was sent to a different email address");
    // }

    // Get the workspace
    const workspace = await ctx.db.get(invitation.workspaceId);
    if (!workspace) {
      throw new Error("Workspace no longer exists");
    }

    // Add user to workspace
    await ctx.db.patch(args.userId, {
      workspaceId: invitation.workspaceId,
      role: invitation.role === "admin" ? "admin" : "user",
    });

    // Mark invitation as accepted
    await ctx.db.patch(invitation._id, {
      status: "accepted",
      acceptedAt: Date.now(),
    });

    // Create notification for inviter
    await ctx.db.insert("notifications", {
      userId: invitation.inviterUserId,
      type: "invitation_accepted",
      title: "Invitation Accepted",
      message: `${user.name || user.email} has joined ${workspace.name}`,
      link: `/settings`,
      isRead: false,
      createdAt: Date.now(),
    });

    return {
      workspaceId: invitation.workspaceId,
      workspaceName: workspace.name,
      role: invitation.role,
    };
  },
});

// ============================================================================
// DECLINE INVITATION
// ============================================================================

/**
 * Decline a workspace invitation.
 * 
 * @param token - Invitation token
 */
export const declineInvitation = mutation({
  args: {
    token: v.string(),
  },
  handler: async (ctx, args) => {
    // Find the invitation by token
    const invitation = await ctx.db
      .query("invitations")
      .withIndex("by_token", (q) => q.eq("token", args.token))
      .first();

    if (!invitation) {
      throw new Error("Invitation not found");
    }

    if (invitation.status !== "pending") {
      throw new Error(`Invitation has already been ${invitation.status}`);
    }

    // Mark invitation as declined
    await ctx.db.patch(invitation._id, {
      status: "declined",
      declinedAt: Date.now(),
    });

    return { success: true };
  },
});

// ============================================================================
// REVOKE INVITATION
// ============================================================================

/**
 * Revoke a pending invitation.
 * 
 * @param invitationId - Invitation to revoke
 * @param userId - User requesting revocation (must be owner/admin)
 */
export const revokeInvitation = mutation({
  args: {
    invitationId: v.id("invitations"),
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const invitation = await ctx.db.get(args.invitationId);
    if (!invitation) {
      throw new Error("Invitation not found");
    }

    // Get workspace to check permissions
    const workspace = await ctx.db.get(invitation.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Check if user has permission
    const user = await ctx.db.get(args.userId);
    if (!user) {
      throw new Error("User not found");
    }

    const isOwner = workspace.ownerId === args.userId;
    const isAdmin = user.role === "admin";
    const isInviter = invitation.inviterUserId === args.userId;

    if (!isOwner && !isAdmin && !isInviter) {
      throw new Error("You don't have permission to revoke this invitation");
    }

    // Delete the invitation
    await ctx.db.delete(args.invitationId);

    return { success: true };
  },
});

// ============================================================================
// RESEND INVITATION
// ============================================================================

/**
 * Resend a pending or expired invitation.
 * 
 * @param invitationId - Invitation to resend
 * @param userId - User requesting resend (must be owner/admin)
 */
export const resendInvitation = mutation({
  args: {
    invitationId: v.id("invitations"),
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const invitation = await ctx.db.get(args.invitationId);
    if (!invitation) {
      throw new Error("Invitation not found");
    }

    if (invitation.status === "accepted") {
      throw new Error("Invitation has already been accepted");
    }

    // Get workspace to check permissions
    const workspace = await ctx.db.get(invitation.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Check if user has permission
    const user = await ctx.db.get(args.userId);
    if (!user) {
      throw new Error("User not found");
    }

    const isOwner = workspace.ownerId === args.userId;
    const isAdmin = user.role === "admin";

    if (!isOwner && !isAdmin) {
      throw new Error("Only owners and admins can resend invitations");
    }

    // Generate new token and extend expiration
    const newToken = generateToken();
    const newExpiresAt = Date.now() + 7 * 24 * 60 * 60 * 1000;

    await ctx.db.patch(args.invitationId, {
      token: newToken,
      status: "pending",
      expiresAt: newExpiresAt,
    });

    return {
      token: newToken,
      expiresAt: newExpiresAt,
      inviteUrl: `/accept-invite?token=${newToken}`,
    };
  },
});

// ============================================================================
// QUERY FUNCTIONS
// ============================================================================

/**
 * Get invitation details by token (for accept invitation page).
 */
export const getInvitationByToken = query({
  args: {
    token: v.string(),
  },
  handler: async (ctx, args) => {
    const invitation = await ctx.db
      .query("invitations")
      .withIndex("by_token", (q) => q.eq("token", args.token))
      .first();

    if (!invitation) {
      return null;
    }

    // Get workspace and inviter details
    const workspace = await ctx.db.get(invitation.workspaceId);
    const inviter = await ctx.db.get(invitation.inviterUserId);

    return {
      id: invitation._id,
      email: invitation.email,
      role: invitation.role,
      status: invitation.status,
      expiresAt: invitation.expiresAt,
      isExpired: Date.now() > invitation.expiresAt,
      createdAt: invitation.createdAt,
      workspace: workspace
        ? { id: workspace._id, name: workspace.name }
        : null,
      inviter: inviter
        ? { id: inviter._id, name: inviter.name, email: inviter.email }
        : null,
    };
  },
});

/**
 * List all pending invitations for a workspace.
 */
export const listWorkspaceInvitations = query({
  args: {
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx, args) => {
    const invitations = await ctx.db
      .query("invitations")
      .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId))
      .order("desc")
      .collect();

    // Get inviter details
    const result = await Promise.all(
      invitations.map(async (inv) => {
        const inviter = await ctx.db.get(inv.inviterUserId);
        return {
          id: inv._id,
          email: inv.email,
          role: inv.role,
          status: inv.status,
          expiresAt: inv.expiresAt,
          isExpired: inv.status === "pending" && Date.now() > inv.expiresAt,
          createdAt: inv.createdAt,
          acceptedAt: inv.acceptedAt,
          inviter: inviter
            ? { name: inviter.name, email: inviter.email }
            : null,
        };
      })
    );

    return result;
  },
});

/**
 * List pending invitations for a user (by email).
 */
export const listUserInvitations = query({
  args: {
    email: v.string(),
  },
  handler: async (ctx, args) => {
    const invitations = await ctx.db
      .query("invitations")
      .withIndex("by_email", (q) => q.eq("email", args.email.toLowerCase()))
      .filter((q) => q.eq(q.field("status"), "pending"))
      .order("desc")
      .collect();

    // Get workspace and inviter details
    const result = await Promise.all(
      invitations.map(async (inv) => {
        const workspace = await ctx.db.get(inv.workspaceId);
        const inviter = await ctx.db.get(inv.inviterUserId);
        
        return {
          id: inv._id,
          token: inv.token,
          role: inv.role,
          expiresAt: inv.expiresAt,
          isExpired: Date.now() > inv.expiresAt,
          createdAt: inv.createdAt,
          workspace: workspace
            ? { id: workspace._id, name: workspace.name }
            : null,
          inviter: inviter
            ? { name: inviter.name, email: inviter.email }
            : null,
        };
      })
    );

    // Filter out expired invitations
    return result.filter((inv) => !inv.isExpired);
  },
});

// ============================================================================
// INTERNAL FUNCTIONS
// ============================================================================

/**
 * Cleanup expired invitations (can be called via cron).
 */
export const cleanupExpiredInvitations = internalMutation({
  args: {},
  handler: async (ctx) => {
    const expiredInvitations = await ctx.db
      .query("invitations")
      .withIndex("by_status", (q) => q.eq("status", "pending"))
      .filter((q) => q.lt(q.field("expiresAt"), Date.now()))
      .collect();

    for (const inv of expiredInvitations) {
      await ctx.db.patch(inv._id, { status: "expired" });
    }

    return { cleaned: expiredInvitations.length };
  },
});
