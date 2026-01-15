import { v } from "convex/values";
import { mutation, query, internalMutation } from "./_generated/server";
import { Doc, Id } from "./_generated/dataModel";
import crypto from "crypto";

// ============================================================================
// API KEY MANAGEMENT
// ============================================================================

/**
 * Generate a new API key
 */
export const generateApiKey = mutation({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    name: v.string(),
    scopes: v.array(v.string()),
    expiresInDays: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    // Generate random API key
    const apiKey = `sk_${generateRandomString(48)}`;
    const keyHash = hashApiKey(apiKey);
    const keyPrefix = apiKey.substring(0, 12); // "sk_" + first 9 chars

    const now = Date.now();
    const expiresAt = args.expiresInDays
      ? now + args.expiresInDays * 24 * 60 * 60 * 1000
      : undefined;

    const apiKeyId = await ctx.db.insert("apiKeys", {
      userId: args.userId,
      workspaceId: args.workspaceId,
      name: args.name,
      keyHash,
      keyPrefix,
      scopes: args.scopes,
      expiresAt,
      createdAt: now,
      isActive: true,
    });

    // Return the actual key only once (won't be stored)
    return {
      apiKeyId,
      apiKey, // This should be shown to user only once!
      keyPrefix,
    };
  },
});

/**
 * List user's API keys
 */
export const listApiKeys = query({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
  },
  handler: async (ctx, args) => {
    const keys = args.workspaceId
      ? await ctx.db
          .query("apiKeys")
          .withIndex("by_workspace", (q) =>
            q.eq("workspaceId", args.workspaceId)
          )
          .collect()
      : await ctx.db
          .query("apiKeys")
          .withIndex("by_user", (q) => q.eq("userId", args.userId))
          .collect();

    // Don't return the full hash
    return keys.map((key) => ({
      _id: key._id,
      name: key.name,
      keyPrefix: key.keyPrefix,
      scopes: key.scopes,
      expiresAt: key.expiresAt,
      lastUsedAt: key.lastUsedAt,
      createdAt: key.createdAt,
      isActive: key.isActive,
    }));
  },
});

/**
 * Revoke an API key
 */
export const revokeApiKey = mutation({
  args: {
    apiKeyId: v.id("apiKeys"),
  },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.apiKeyId, {
      isActive: false,
    });

    return { success: true };
  },
});

/**
 * Validate API key (internal use)
 */
export const validateApiKey = internalMutation({
  args: {
    apiKey: v.string(),
  },
  handler: async (ctx, args) => {
    const keyHash = hashApiKey(args.apiKey);
    const keyPrefix = args.apiKey.substring(0, 12);

    // Find by prefix first for performance
    const candidates = await ctx.db
      .query("apiKeys")
      .withIndex("by_key_prefix", (q) => q.eq("keyPrefix", keyPrefix))
      .collect();

    // Then check hash
    const apiKey = candidates.find((k) => k.keyHash === keyHash);

    if (!apiKey) {
      return { valid: false, error: "Invalid API key" };
    }

    if (!apiKey.isActive) {
      return { valid: false, error: "API key is inactive" };
    }

    if (apiKey.expiresAt && apiKey.expiresAt < Date.now()) {
      return { valid: false, error: "API key has expired" };
    }

    // Update last used timestamp
    await ctx.db.patch(apiKey._id, {
      lastUsedAt: Date.now(),
    });

    return {
      valid: true,
      userId: apiKey.userId,
      workspaceId: apiKey.workspaceId,
      scopes: apiKey.scopes,
    };
  },
});

// ============================================================================
// GRAPH VISUALIZATION
// ============================================================================

/**
 * Generate graph visualization data
 */
export const getGraphVisualization = query({
  args: {
    documentId: v.optional(v.id("documents")),
    userId: v.optional(v.id("users")),
    workspaceId: v.optional(v.id("workspaces")),
    maxNodes: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const maxNodes = args.maxNodes ?? 100;

    // Get nodes
    let nodes;
    if (args.documentId) {
      nodes = await ctx.db
        .query("graphNodes")
        .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
        .take(maxNodes);
    } else {
      nodes = await ctx.db
        .query("graphNodes")
        .order("desc")
        .take(maxNodes);
    }

    // Get edges related to these nodes
    const nodeIds = nodes.map((n) => n.nodeId);
    const edges = [];

    for (const nodeId of nodeIds) {
      const outgoing = await ctx.db
        .query("graphEdges")
        .withIndex("by_source", (q) => q.eq("sourceNodeId", nodeId))
        .collect();

      const incoming = await ctx.db
        .query("graphEdges")
        .withIndex("by_target", (q) => q.eq("targetNodeId", nodeId))
        .collect();

      edges.push(...outgoing, ...incoming);
    }

    // Deduplicate edges
    const uniqueEdges = Array.from(
      new Map(edges.map((e) => [e.edgeId, e])).values()
    );

    return {
      nodes: nodes.map((n) => ({
        id: n.nodeId,
        label: n.label,
        type: n.nodeType,
        properties: n.properties,
      })),
      edges: uniqueEdges.map((e) => ({
        id: e.edgeId,
        source: e.sourceNodeId,
        target: e.targetNodeId,
        type: e.relationshipType,
        weight: e.weight,
      })),
    };
  },
});

/**
 * Create graph node
 */
export const createGraphNode = mutation({
  args: {
    nodeId: v.string(),
    nodeType: v.string(),
    label: v.string(),
    documentId: v.optional(v.id("documents")),
    entityId: v.optional(v.id("entities")),
    chunkId: v.optional(v.id("chunks")),
    properties: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    return await ctx.db.insert("graphNodes", {
      ...args,
      createdAt: Date.now(),
    });
  },
});

/**
 * Create graph edge
 */
export const createGraphEdge = mutation({
  args: {
    edgeId: v.string(),
    sourceNodeId: v.string(),
    targetNodeId: v.string(),
    relationshipType: v.string(),
    weight: v.optional(v.number()),
    properties: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    return await ctx.db.insert("graphEdges", {
      ...args,
      createdAt: Date.now(),
    });
  },
});

// ============================================================================
// HELPER FUNCTIONS
// ============================================================================

function generateRandomString(length: number): string {
  return crypto.randomBytes(length).toString("base64url").slice(0, length);
}

function hashApiKey(apiKey: string): string {
  return crypto.createHash("sha256").update(apiKey).digest("hex");
}
