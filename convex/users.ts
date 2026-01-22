import { v } from "convex/values";
import { mutation, query } from "./_generated/server";
import { getAuthUserId } from "@convex-dev/auth/server";

// ============================================================================
// USER MANAGEMENT
// ============================================================================

/**
 * Get current authenticated user (uses Convex Auth session)
 */
export const getCurrentUserByAuth = query({
  args: {},
  handler: async (ctx) => {
    const userId = await getAuthUserId(ctx);
    if (!userId) return null;
    
    const user = await ctx.db.get(userId);
    if (!user) return null;
    
    // Initialize SAGE-specific fields if not present
    return {
      ...user,
      role: user.role || "user",
      createdAt: user.createdAt || Date.now(),
      isActive: user.isActive ?? true,
    };
  },
});

/**
 * Create or update user (called from auth provider)
 */
export const upsertUser = mutation({
  args: {
    email: v.string(),
    name: v.string(),
    avatarUrl: v.optional(v.string()),
  },
  handler: async (ctx: any, args: any) => {
    // Check if user exists by email
    const user = await ctx.db
      .query("users")
      .withIndex("email", (q: any) => q.eq("email", args.email))
      .first();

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
 * Get user by ID
 */
export const get = query({
  args: {
    id: v.id("users"),
  },
  handler: async (ctx, args) => {
    return await ctx.db.get(args.id);
  },
});

/**
 * Get current user by ID (legacy - prefer getCurrentUserByAuth)
 */
export const getCurrentUser = query({
  args: {
    userId: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    const userId = ctx.db.normalizeId("users", args.userId);
    if (!userId) return null;
    const user = await ctx.db.get(userId);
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
    userId: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    const userId = ctx.db.normalizeId("users", args.userId);
    if (!userId) return [];
    const ownedWorkspaces = await ctx.db
      .query("workspaces")
      .withIndex("by_owner", (q: any) => q.eq("ownerId", userId))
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

// ============================================================================
// USER LLM PREFERENCES
// ============================================================================

/**
 * Get user's LLM preferences
 */
export const getUserLLMPreferences = query({
  args: {
    userId: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    // Default preferences to return
    const defaultPrefs = {
      userId: args.userId,
      hasOpenRouterKey: false,
      openrouterModel: null,
      preferredProvider: "default" as const,
      temperature: 0.7,
      maxTokens: 2048,
    };

    // Validate that we have a userId
    if (!args.userId || typeof args.userId !== 'string' || args.userId.trim() === '') {
      return defaultPrefs;
    }

    // Try to normalize the ID - this will return null if it's not a valid Convex ID
    let userId;
    try {
      userId = ctx.db.normalizeId("users", args.userId);
    } catch {
      // normalizeId can throw on malformed IDs
      return defaultPrefs;
    }
    
    if (!userId) {
      // If valid ID check fails, return defaults instead of crashing
      return defaultPrefs;
    }

    try {
      const prefs = await ctx.db
        .query("userLLMPreferences")
        .withIndex("by_user", (q: any) => q.eq("userId", userId))
        .first();

      if (!prefs) {
        // Return default preferences
        return defaultPrefs;
      }

      // Don't return the actual API key, just whether it exists
      return {
        userId: String(prefs.userId),
        hasOpenRouterKey: !!prefs.openrouterApiKey,
        openrouterModel: prefs.openrouterModel || null,
        preferredProvider: prefs.preferredProvider || "default",
        temperature: prefs.temperature ?? 0.7,
        maxTokens: prefs.maxTokens ?? 2048,
        updatedAt: prefs.updatedAt,
      };
    } catch (error) {
      console.error("Error fetching LLM preferences:", error);
      // Return defaults on error to prevent UI crash
      return defaultPrefs;
    }
  },
});

/**
 * Get user's OpenRouter API key (internal use only - returns actual key)
 */
export const getUserOpenRouterKey = query({
  args: {
    userId: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    const userId = ctx.db.normalizeId("users", args.userId);
    if (!userId) return null;

    const prefs = await ctx.db
      .query("userLLMPreferences")
      .withIndex("by_user", (q: any) => q.eq("userId", userId))
      .first();

    if (!prefs || !prefs.openrouterApiKey) {
      return null;
    }

    return {
      apiKey: prefs.openrouterApiKey,
      model: prefs.openrouterModel,
    };
  },
});

/**
 * Save user's LLM preferences (including OpenRouter API key)
 */
export const saveUserLLMPreferences = mutation({
  args: {
    userId: v.string(),
    openrouterApiKey: v.optional(v.string()),
    openrouterModel: v.optional(v.string()),
    preferredProvider: v.optional(v.union(
      v.literal("openrouter"),
      v.literal("gemini"),
      v.literal("ollama"),
      v.literal("default")
    )),
    temperature: v.optional(v.number()),
    maxTokens: v.optional(v.number()),
  },
  handler: async (ctx: any, args: any) => {
    const userId = ctx.db.normalizeId("users", args.userId);
    if (!userId) {
      throw new Error("Invalid user ID");
    }

    const { userId: _, ...updates } = args;

    // Check if preferences already exist
    const existing = await ctx.db
      .query("userLLMPreferences")
      .withIndex("by_user", (q: any) => q.eq("userId", userId))
      .first();

    // Clean updates - remove undefined values but keep empty string (to clear API key)
    const cleanUpdates: any = {};
    for (const [key, value] of Object.entries(updates)) {
      if (value !== undefined) {
        cleanUpdates[key] = value;
      }
    }
    cleanUpdates.updatedAt = Date.now();

    if (existing) {
      // Update existing preferences
      await ctx.db.patch(existing._id, cleanUpdates);
      return existing._id;
    } else {
      // Create new preferences
      const prefsId = await ctx.db.insert("userLLMPreferences", {
        userId,
        ...cleanUpdates,
        createdAt: Date.now(),
      });
      return prefsId;
    }
  },
});

/**
 * Delete user's OpenRouter API key
 */
export const deleteUserOpenRouterKey = mutation({
  args: {
    userId: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    const userId = ctx.db.normalizeId("users", args.userId);
    if (!userId) {
      throw new Error("Invalid user ID");
    }

    const prefs = await ctx.db
      .query("userLLMPreferences")
      .withIndex("by_user", (q: any) => q.eq("userId", userId))
      .first();

    if (prefs) {
      await ctx.db.patch(prefs._id, {
        openrouterApiKey: undefined,
        updatedAt: Date.now(),
      });
    }

    return { success: true };
  },
});

/**
 * Validate an OpenRouter API key by making a test request
 */
export const validateOpenRouterKey = mutation({
  args: {
    apiKey: v.string(),
  },
  handler: async (_ctx: any, args: any) => {
    try {
      // Make a simple API call to validate the key
      const response = await fetch("https://openrouter.ai/api/v1/models", {
        headers: {
          "Authorization": `Bearer ${args.apiKey}`,
        },
      });

      if (response.ok) {
        const data = await response.json();
        return {
          valid: true,
          modelCount: data.data?.length || 0,
        };
      } else {
        return {
          valid: false,
          error: `API returned ${response.status}`,
        };
      }
    } catch (error: any) {
      return {
        valid: false,
        error: error.message || "Failed to validate key",
      };
    }
  },
});
