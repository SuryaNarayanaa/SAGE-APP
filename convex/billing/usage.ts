/**
 * Usage Tracking Functions
 *
 * Track and query usage metrics for billing and analytics.
 */

import { v } from "convex/values";
import { mutation, query, internalMutation } from "../_generated/server";
import { internal } from "../_generated/api";

/**
 * Get the current billing period string (YYYY-MM format)
 */
function getCurrentBillingPeriod(): string {
  return new Date().toISOString().substring(0, 7);
}

/**
 * Track a usage event.
 * Called after any billable action (document upload, query, etc.)
 */
export const trackUsage = mutation({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    resourceType: v.string(), // "documents", "queries", "storage", "api_calls"
    action: v.string(), // "upload", "process", "query", "delete", etc.
    quantity: v.number(), // count or bytes
    metadata: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    const now = Date.now();
    const billingPeriod = getCurrentBillingPeriod();

    // Insert usage record
    await ctx.db.insert("usage", {
      userId: args.userId,
      workspaceId: args.workspaceId,
      resourceType: args.resourceType,
      action: args.action,
      quantity: args.quantity,
      metadata: args.metadata,
      timestamp: now,
      billingPeriod,
    });

    // Update quota usage
    await ctx.scheduler.runAfter(0, internal.billing.quotas.incrementQuotaUsage, {
      userId: args.userId,
      workspaceId: args.workspaceId,
      resourceType: args.resourceType,
      quantity: args.quantity,
    });

    return { success: true, billingPeriod };
  },
});

/**
 * Internal mutation to track usage (for internal use by other functions)
 */
export const trackUsageInternal = internalMutation({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    resourceType: v.string(),
    action: v.string(),
    quantity: v.number(),
    metadata: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    const now = Date.now();
    const billingPeriod = getCurrentBillingPeriod();

    await ctx.db.insert("usage", {
      userId: args.userId,
      workspaceId: args.workspaceId,
      resourceType: args.resourceType,
      action: args.action,
      quantity: args.quantity,
      metadata: args.metadata,
      timestamp: now,
      billingPeriod,
    });

    // Update quota
    await ctx.scheduler.runAfter(0, internal.billing.quotas.incrementQuotaUsage, {
      userId: args.userId,
      workspaceId: args.workspaceId,
      resourceType: args.resourceType,
      quantity: args.quantity,
    });
  },
});

/**
 * Get usage summary for a workspace in a billing period.
 */
export const getUsageSummary = query({
  args: {
    workspaceId: v.id("workspaces"),
    billingPeriod: v.optional(v.string()), // Defaults to current period
  },
  handler: async (ctx, args) => {
    const period = args.billingPeriod || getCurrentBillingPeriod();

    const usageRecords = await ctx.db
      .query("usage")
      .withIndex("by_workspace_and_period", (q) =>
        q.eq("workspaceId", args.workspaceId).eq("billingPeriod", period)
      )
      .collect();

    // Aggregate by resource type
    const summary = {
      documents: { count: 0, totalSize: 0 },
      queries: { count: 0 },
      storage: { totalBytes: 0 },
      api_calls: { count: 0 },
      period,
    };

    for (const record of usageRecords) {
      switch (record.resourceType) {
        case "documents":
          summary.documents.count++;
          summary.documents.totalSize += record.quantity;
          break;
        case "queries":
          summary.queries.count++;
          break;
        case "storage":
          // For storage, we track the cumulative total
          summary.storage.totalBytes = Math.max(
            summary.storage.totalBytes,
            record.quantity
          );
          break;
        case "api_calls":
          summary.api_calls.count++;
          break;
      }
    }

    return summary;
  },
});

/**
 * Get usage summary for a user across all workspaces.
 */
export const getUserUsageSummary = query({
  args: {
    userId: v.id("users"),
    billingPeriod: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const period = args.billingPeriod || getCurrentBillingPeriod();

    const usageRecords = await ctx.db
      .query("usage")
      .withIndex("by_user_and_period", (q) =>
        q.eq("userId", args.userId).eq("billingPeriod", period)
      )
      .collect();

    const summary = {
      documents: { count: 0, totalSize: 0 },
      queries: { count: 0 },
      storage: { totalBytes: 0 },
      api_calls: { count: 0 },
      period,
    };

    for (const record of usageRecords) {
      switch (record.resourceType) {
        case "documents":
          summary.documents.count++;
          summary.documents.totalSize += record.quantity;
          break;
        case "queries":
          summary.queries.count++;
          break;
        case "storage":
          summary.storage.totalBytes = Math.max(
            summary.storage.totalBytes,
            record.quantity
          );
          break;
        case "api_calls":
          summary.api_calls.count++;
          break;
      }
    }

    return summary;
  },
});

/**
 * Get detailed usage history for a workspace.
 */
export const getUsageHistory = query({
  args: {
    workspaceId: v.id("workspaces"),
    resourceType: v.optional(v.string()),
    limit: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    let query = ctx.db
      .query("usage")
      .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId))
      .order("desc");

    const records = await query.take(args.limit || 100);

    // Filter by resource type if specified
    if (args.resourceType) {
      return records.filter((r) => r.resourceType === args.resourceType);
    }

    return records;
  },
});

/**
 * Get usage by day for the current month (for charts).
 */
export const getDailyUsage = query({
  args: {
    workspaceId: v.id("workspaces"),
    resourceType: v.string(),
  },
  handler: async (ctx, args) => {
    const period = getCurrentBillingPeriod();

    const usageRecords = await ctx.db
      .query("usage")
      .withIndex("by_workspace_and_period", (q) =>
        q.eq("workspaceId", args.workspaceId).eq("billingPeriod", period)
      )
      .filter((q) => q.eq(q.field("resourceType"), args.resourceType))
      .collect();

    // Group by day
    const dailyUsage: Record<string, number> = {};

    for (const record of usageRecords) {
      const day = new Date(record.timestamp).toISOString().substring(0, 10);
      dailyUsage[day] = (dailyUsage[day] || 0) + record.quantity;
    }

    // Convert to array sorted by date
    return Object.entries(dailyUsage)
      .map(([date, value]) => ({ date, value }))
      .sort((a, b) => a.date.localeCompare(b.date));
  },
});

/**
 * Get total usage counts for the current billing period.
 * Used for displaying current usage vs. limits.
 */
export const getCurrentPeriodTotals = query({
  args: {
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx, args) => {
    // Get workspace to determine plan
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Get all quota records for this workspace
    const quotas = await ctx.db
      .query("quotas")
      .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId))
      .collect();

    // Build response with current usage
    const totals: Record<string, { used: number; limit: number | null }> = {};

    for (const quota of quotas) {
      totals[quota.resourceType] = {
        used: quota.used,
        limit: quota.limit === 0 ? null : quota.limit, // 0 means unlimited in our system
      };
    }

    return {
      plan: workspace.plan,
      period: getCurrentBillingPeriod(),
      totals,
    };
  },
});
