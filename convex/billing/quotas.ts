/**
 * Quota Management Functions
 *
 * Check and enforce usage limits based on plan tier.
 */

import { v } from "convex/values";
import { query, mutation, internalMutation } from "../_generated/server";
import { PLANS, type ResourceType, type QuotaPeriod } from "./plans";

/**
 * Get the current billing period string (YYYY-MM format)
 */
function getCurrentBillingPeriod(): string {
  return new Date().toISOString().substring(0, 7);
}

/**
 * Calculate when a quota should reset based on period.
 */
function getNextResetTime(period: QuotaPeriod): number | null {
  const now = new Date();

  switch (period) {
    case "daily":
      // Reset at midnight tomorrow
      const tomorrow = new Date(now);
      tomorrow.setDate(tomorrow.getDate() + 1);
      tomorrow.setHours(0, 0, 0, 0);
      return tomorrow.getTime();

    case "monthly":
      // Reset on first of next month
      const nextMonth = new Date(now.getFullYear(), now.getMonth() + 1, 1);
      return nextMonth.getTime();

    case "total":
      // Never resets
      return null;

    default:
      return null;
  }
}

/**
 * Check if a quota allows the requested usage.
 * Call this BEFORE performing a billable action.
 */
export const checkQuota = query({
  args: {
    workspaceId: v.id("workspaces"),
    resourceType: v.string(), // "documents", "queries", "storage", "api_calls"
    requestedQuantity: v.optional(v.number()), // Default 1
  },
  handler: async (ctx, args) => {
    const requestedQty = args.requestedQuantity ?? 1;

    // Get workspace to determine plan
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      return {
        allowed: false,
        reason: "Workspace not found",
        limit: 0,
        used: 0,
        remaining: 0,
      };
    }

    // Get plan limits
    const plan = PLANS[workspace.plan];
    if (!plan) {
      return {
        allowed: false,
        reason: "Invalid plan",
        limit: 0,
        used: 0,
        remaining: 0,
      };
    }

    const quotaLimit = plan.quotas[args.resourceType as ResourceType];
    if (!quotaLimit) {
      return {
        allowed: false,
        reason: `Unknown resource type: ${args.resourceType}`,
        limit: 0,
        used: 0,
        remaining: 0,
      };
    }

    // Unlimited plan
    if (quotaLimit.limit === null) {
      return {
        allowed: true,
        limit: null,
        used: 0,
        remaining: null,
        unlimited: true,
      };
    }

    // Get current usage from quota record
    const quotaRecord = await ctx.db
      .query("quotas")
      .withIndex("by_workspace_and_resource", (q) =>
        q
          .eq("workspaceId", args.workspaceId)
          .eq("resourceType", args.resourceType)
      )
      .first();

    const currentUsed = quotaRecord?.used || 0;
    const newTotal = currentUsed + requestedQty;

    // Check if quota allows this usage
    if (newTotal > quotaLimit.limit) {
      return {
        allowed: false,
        reason: `Quota exceeded for ${args.resourceType}`,
        limit: quotaLimit.limit,
        used: currentUsed,
        remaining: Math.max(0, quotaLimit.limit - currentUsed),
        percentUsed: Math.round((currentUsed / quotaLimit.limit) * 100),
      };
    }

    return {
      allowed: true,
      limit: quotaLimit.limit,
      used: currentUsed,
      remaining: quotaLimit.limit - newTotal,
      percentUsed: Math.round((newTotal / quotaLimit.limit) * 100),
    };
  },
});

/**
 * Internal mutation to increment quota usage.
 * Called by trackUsage after recording usage event.
 */
export const incrementQuotaUsage = internalMutation({
  args: {
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    resourceType: v.string(),
    quantity: v.number(),
  },
  handler: async (ctx, args) => {
    if (!args.workspaceId) {
      // If no workspace, we can't track quota
      return;
    }

    // Get workspace to determine plan limits
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      return;
    }

    const plan = PLANS[workspace.plan];
    if (!plan) {
      return;
    }

    const quotaLimit = plan.quotas[args.resourceType as ResourceType];
    if (!quotaLimit || quotaLimit.limit === null) {
      // Unlimited or unknown resource type
      return;
    }

    // Find existing quota record
    const quotaRecord = await ctx.db
      .query("quotas")
      .withIndex("by_workspace_and_resource", (q) =>
        q
          .eq("workspaceId", args.workspaceId)
          .eq("resourceType", args.resourceType)
      )
      .first();

    const now = Date.now();

    if (quotaRecord) {
      // Check if quota needs to be reset (period expired)
      if (quotaRecord.resetAt && quotaRecord.resetAt <= now) {
        // Reset the quota
        await ctx.db.patch(quotaRecord._id, {
          used: args.quantity,
          resetAt: getNextResetTime(quotaLimit.period) ?? undefined,
          updatedAt: now,
        });
      } else {
        // Increment usage
        await ctx.db.patch(quotaRecord._id, {
          used: quotaRecord.used + args.quantity,
          updatedAt: now,
        });
      }
    } else {
      // Create new quota record
      await ctx.db.insert("quotas", {
        userId: args.userId,
        workspaceId: args.workspaceId,
        resourceType: args.resourceType,
        limit: quotaLimit.limit,
        used: args.quantity,
period: quotaLimit.period,
        resetAt: getNextResetTime(quotaLimit.period) ?? undefined,
        createdAt: now,
        updatedAt: now,
      });
    }
  },
});

/**
 * Initialize quotas for a new workspace.
 */
export const initializeQuotas = mutation({
  args: {
    workspaceId: v.id("workspaces"),
    ownerId: v.id("users"),
  },
  handler: async (ctx, args) => {
    // Get workspace to determine plan
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    const plan = PLANS[workspace.plan];
    if (!plan) {
      throw new Error("Invalid plan");
    }

    const now = Date.now();
    const resourceTypes: ResourceType[] = [
      "documents",
      "queries",
      "storage",
      "api_calls",
    ];

    // Create quota records for each resource type
    for (const resourceType of resourceTypes) {
      const quotaLimit = plan.quotas[resourceType];

      await ctx.db.insert("quotas", {
        userId: args.ownerId,
        workspaceId: args.workspaceId,
        resourceType,
        limit: quotaLimit.limit ?? 0, // 0 means unlimited
        used: 0,
        period: quotaLimit.period,
        resetAt: getNextResetTime(quotaLimit.period) ?? undefined,
        createdAt: now,
        updatedAt: now,
      });
    }

    return { success: true };
  },
});

/**
 * Update quotas when a workspace plan changes.
 * Called when upgrading or downgrading plans.
 */
export const updateQuotasForPlan = internalMutation({
  args: {
    workspaceId: v.id("workspaces"),
    newPlan: v.string(),
  },
  handler: async (ctx, args) => {
    const plan = PLANS[args.newPlan as keyof typeof PLANS];
    if (!plan) {
      throw new Error("Invalid plan");
    }

    const now = Date.now();
    const resourceTypes: ResourceType[] = [
      "documents",
      "queries",
      "storage",
      "api_calls",
    ];

    // Update quota records for each resource type
    for (const resourceType of resourceTypes) {
      const quotaLimit = plan.quotas[resourceType];

      // Find existing quota record
      const quotaRecord = await ctx.db
        .query("quotas")
        .withIndex("by_workspace_and_resource", (q) =>
          q
            .eq("workspaceId", args.workspaceId)
            .eq("resourceType", resourceType)
        )
        .first();

      if (quotaRecord) {
        // Update existing quota record with new limits
        await ctx.db.patch(quotaRecord._id, {
          limit: quotaLimit.limit ?? 0,
          period: quotaLimit.period,
          resetAt: getNextResetTime(quotaLimit.period) ?? undefined,
          updatedAt: now,
        });
      } else {
        // Create new quota record if it doesn't exist
        await ctx.db.insert("quotas", {
          workspaceId: args.workspaceId,
          resourceType,
          limit: quotaLimit.limit ?? 0,
          used: 0,
          period: quotaLimit.period,
          resetAt: getNextResetTime(quotaLimit.period) ?? undefined,
          createdAt: now,
          updatedAt: now,
        });
      }
    }
  },
});
