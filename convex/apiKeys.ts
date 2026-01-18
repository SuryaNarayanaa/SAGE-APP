/**
 * API Key Management Functions
 * 
 * Handles creation, verification, and management of API keys for external API access.
 * Keys are hashed using SHA-256 before storage for security.
 */

import { v } from "convex/values";
import { query, mutation, internalMutation } from "./_generated/server";
import { Doc, Id } from "./_generated/dataModel";

/**
 * Verify an API key and return user context.
 * 
 * Called by the Python AI service to authenticate API requests.
 * 
 * @param keyPrefix - First 8 characters of the key (for indexed lookup)
 * @param keyHash - SHA256 hash of the full API key
 * @returns User context if valid, null if invalid/expired
 */
export const verifyKey = query({
  args: {
    keyPrefix: v.string(),
    keyHash: v.string(),
  },
  handler: async (ctx, args) => {
    // Look up key by prefix (indexed for fast lookup)
    const apiKey = await ctx.db
      .query("apiKeys")
      .withIndex("by_key_prefix", (q) => q.eq("keyPrefix", args.keyPrefix))
      .first();

    if (!apiKey) {
      return null;
    }

    // Verify hash matches
    if (apiKey.keyHash !== args.keyHash) {
      return null;
    }

    // Check if key is active
    if (!apiKey.isActive) {
      return null;
    }

    // Check expiration
    if (apiKey.expiresAt && apiKey.expiresAt < Date.now()) {
      return null;
    }

    // Note: Cannot update lastUsedAt here as queries are read-only
    // The AI service should call updateKeyLastUsed mutation after verification

    // Return user context
    return {
      key_id: apiKey._id,
      user_id: apiKey.userId,
      workspace_id: apiKey.workspaceId,
      scopes: apiKey.scopes,
      is_active: apiKey.isActive,
    };
  },
});

/**
 * Create a new API key for a user.
 * 
 * @param userId - User creating the key
 * @param name - Human-readable name for the key
 * @param keyHash - SHA256 hash of the generated key
 * @param keyPrefix - First 8 characters for indexed lookup
 * @param scopes - Array of permission scopes
 * @param expiresAt - Optional expiration timestamp
 * @returns The created API key ID
 */
export const createKey = mutation({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    name: v.string(),
    keyHash: v.string(),
    keyPrefix: v.string(),
    scopes: v.array(v.string()),
    expiresAt: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    // Verify user exists
    const user = await ctx.db.get(args.userId);
    if (!user) {
      throw new Error("User not found");
    }

    // Create the API key
    const keyId = await ctx.db.insert("apiKeys", {
      userId: args.userId,
      workspaceId: args.workspaceId,
      name: args.name,
      keyHash: args.keyHash,
      keyPrefix: args.keyPrefix,
      scopes: args.scopes,
      expiresAt: args.expiresAt,
      lastUsedAt: undefined,
      createdAt: Date.now(),
      isActive: true,
    });

    return keyId;
  },
});

/**
 * List all API keys for a user.
 * 
 * Note: Does NOT return the actual keys or hashes, only metadata.
 */
export const listUserKeys = query({
  args: {
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const keys = await ctx.db
      .query("apiKeys")
      .withIndex("by_user", (q) => q.eq("userId", args.userId))
      .collect();

    // Return metadata only (never expose hashes)
    return keys.map((key) => ({
      id: key._id,
      name: key.name,
      keyPrefix: key.keyPrefix,
      scopes: key.scopes,
      isActive: key.isActive,
      createdAt: key.createdAt,
      lastUsedAt: key.lastUsedAt,
      expiresAt: key.expiresAt,
    }));
  },
});

/**
 * Revoke an API key (mark as inactive).
 */
export const revokeKey = mutation({
  args: {
    keyId: v.id("apiKeys"),
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const key = await ctx.db.get(args.keyId);

    if (!key) {
      throw new Error("API key not found");
    }

    // Verify ownership
    if (key.userId !== args.userId) {
      throw new Error("Unauthorized: You can only revoke your own API keys");
    }

    // Mark as inactive
    await ctx.db.patch(args.keyId, {
      isActive: false,
    });

    return { success: true };
  },
});

/**
 * Delete an API key permanently.
 */
export const deleteKey = mutation({
  args: {
    keyId: v.id("apiKeys"),
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const key = await ctx.db.get(args.keyId);

    if (!key) {
      throw new Error("API key not found");
    }

    // Verify ownership
    if (key.userId !== args.userId) {
      throw new Error("Unauthorized: You can only delete your own API keys");
    }

    // Delete the key
    await ctx.db.delete(args.keyId);

    return { success: true };
  },
});

/**
 * Update API key scopes.
 */
export const updateKeyScopes = mutation({
  args: {
    keyId: v.id("apiKeys"),
    userId: v.id("users"),
    scopes: v.array(v.string()),
  },
  handler: async (ctx, args) => {
    const key = await ctx.db.get(args.keyId);

    if (!key) {
      throw new Error("API key not found");
    }

    // Verify ownership
    if (key.userId !== args.userId) {
      throw new Error("Unauthorized: You can only modify your own API keys");
    }

    // Update scopes
    await ctx.db.patch(args.keyId, {
      scopes: args.scopes,
    });

    return { success: true };
  },
});

/**
 * Update the lastUsedAt timestamp for an API key.
 * Called by the AI service after successful key verification.
 */
export const updateKeyLastUsed = internalMutation({
  args: {
    keyId: v.id("apiKeys"),
  },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.keyId, {
      lastUsedAt: Date.now(),
    });
  },
});

/**
 * Get statistics for API key usage.
 */
export const getKeyStats = query({
  args: {
    keyId: v.id("apiKeys"),
    userId: v.id("users"),
  },
  handler: async (ctx, args) => {
    const key = await ctx.db.get(args.keyId);

    if (!key) {
      throw new Error("API key not found");
    }

    // Verify ownership
    if (key.userId !== args.userId) {
      throw new Error("Unauthorized");
    }

    // Calculate stats
    const now = Date.now();
    const daysSinceCreation = Math.floor((now - key.createdAt) / (1000 * 60 * 60 * 24));
    const daysSinceLastUse = key.lastUsedAt
      ? Math.floor((now - key.lastUsedAt) / (1000 * 60 * 60 * 24))
      : null;

    return {
      name: key.name,
      keyPrefix: key.keyPrefix,
      scopes: key.scopes,
      isActive: key.isActive,
      createdAt: key.createdAt,
      lastUsedAt: key.lastUsedAt,
      expiresAt: key.expiresAt,
      daysSinceCreation,
      daysSinceLastUse,
      isExpired: key.expiresAt ? key.expiresAt < now : false,
    };
  },
});
