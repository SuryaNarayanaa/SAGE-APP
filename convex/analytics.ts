import { v } from "convex/values";
import { mutation, query, internalMutation } from "./_generated/server";
import { Doc, Id } from "./_generated/dataModel";

// ============================================================================
// USAGE TRACKING
// ============================================================================

/**
 * Track usage event
 */
export const trackUsage = mutation({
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
    const billingPeriod = new Date(now).toISOString().slice(0, 7); // "2024-01"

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

    // Update quota if exists
    const quota = args.workspaceId
      ? await ctx.db
          .query("quotas")
          .withIndex("by_workspace_and_resource", (q) =>
            q
              .eq("workspaceId", args.workspaceId)
              .eq("resourceType", args.resourceType)
          )
          .first()
      : await ctx.db
          .query("quotas")
          .withIndex("by_user_and_resource", (q) =>
            q.eq("userId", args.userId).eq("resourceType", args.resourceType)
          )
          .first();

    if (quota) {
      await ctx.db.patch(quota._id, {
        used: quota.used + args.quantity,
        updatedAt: now,
      });
    }

    return { success: true };
  },
});

/**
 * Get usage summary for a period
 */
export const getUsageSummary = query({
  args: {
    userId: v.optional(v.id("users")),
    workspaceId: v.optional(v.id("workspaces")),
    billingPeriod: v.string(),
  },
  handler: async (ctx, args) => {
    let usageRecords;

    if (args.workspaceId) {
      usageRecords = await ctx.db
        .query("usage")
        .withIndex("by_workspace_and_period", (q) =>
          q
            .eq("workspaceId", args.workspaceId)
            .eq("billingPeriod", args.billingPeriod)
        )
        .collect();
    } else if (args.userId) {
      usageRecords = await ctx.db
        .query("usage")
        .withIndex("by_user_and_period", (q: any) =>
          q.eq("userId", args.userId).eq("billingPeriod", args.billingPeriod)
        )
        .collect();
    } else {
      return null;
    }

    // Group by resource type
    const summary: Record<string, { count: number; total: number }> = {};

    for (const record of usageRecords) {
      if (!summary[record.resourceType]) {
        summary[record.resourceType] = { count: 0, total: 0 };
      }
      summary[record.resourceType].count++;
      summary[record.resourceType].total += record.quantity;
    }

    return {
      period: args.billingPeriod,
      summary,
      totalRecords: usageRecords.length,
    };
  },
});

/**
 * Get detailed usage history
 */
export const getUsageHistory = query({
  args: {
    userId: v.optional(v.id("users")),
    workspaceId: v.optional(v.id("workspaces")),
    resourceType: v.optional(v.string()),
    limit: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const limit = args.limit ?? 100;
    let usage;

    if (args.workspaceId) {
      usage = await ctx.db
        .query("usage")
        .withIndex("by_workspace", (q) =>
          q.eq("workspaceId", args.workspaceId)
        )
        .order("desc")
        .take(limit);
    } else if (args.userId) {
      usage = await ctx.db
        .query("usage")
        .withIndex("by_user", (q: any) => q.eq("userId", args.userId))
        .order("desc")
        .take(limit);
    } else {
      return [];
    }

    // Filter by resource type if specified
    if (args.resourceType) {
      usage = usage.filter((u) => u.resourceType === args.resourceType);
    }

    return usage;
  },
});

// ============================================================================
// QUOTA MANAGEMENT
// ============================================================================

/**
 * Set or update quota
 */
export const setQuota = mutation({
  args: {
    userId: v.optional(v.id("users")),
    workspaceId: v.optional(v.id("workspaces")),
    resourceType: v.string(),
    limit: v.number(),
    period: v.string(),
  },
  handler: async (ctx, args) => {
    const now = Date.now();

    // Check if quota exists
    let existingQuota;
    if (args.workspaceId) {
      existingQuota = await ctx.db
        .query("quotas")
        .withIndex("by_workspace_and_resource", (q) =>
          q
            .eq("workspaceId", args.workspaceId)
            .eq("resourceType", args.resourceType)
        )
        .first();
    } else if (args.userId) {
      existingQuota = await ctx.db
        .query("quotas")
        .withIndex("by_user_and_resource", (q) =>
          q.eq("userId", args.userId).eq("resourceType", args.resourceType)
        )
        .first();
    }

    if (existingQuota) {
      // Update existing quota
      await ctx.db.patch(existingQuota._id, {
        limit: args.limit,
        period: args.period,
        updatedAt: now,
      });
      return existingQuota._id;
    } else {
      // Create new quota
      const resetAt =
        args.period === "monthly"
          ? getNextMonthTimestamp()
          : args.period === "daily"
          ? getNextDayTimestamp()
          : undefined;

      const quotaId = await ctx.db.insert("quotas", {
        userId: args.userId,
        workspaceId: args.workspaceId,
        resourceType: args.resourceType,
        limit: args.limit,
        used: 0,
        period: args.period,
        resetAt,
        createdAt: now,
        updatedAt: now,
      });

      return quotaId;
    }
  },
});

/**
 * Get all quotas for user or workspace
 */
export const getQuotas = query({
  args: {
    userId: v.optional(v.id("users")),
    workspaceId: v.optional(v.id("workspaces")),
  },
  handler: async (ctx, args) => {
    if (args.workspaceId) {
      return await ctx.db
        .query("quotas")
        .withIndex("by_workspace", (q) =>
          q.eq("workspaceId", args.workspaceId)
        )
        .collect();
    } else if (args.userId) {
      return await ctx.db
        .query("quotas")
        .withIndex("by_user", (q) => q.eq("userId", args.userId))
        .collect();
    }
    return [];
  },
});

/**
 * Check if quota exceeded
 */
export const checkQuota = query({
  args: {
    userId: v.optional(v.id("users")),
    workspaceId: v.optional(v.id("workspaces")),
    resourceType: v.string(),
    quantity: v.number(),
  },
  handler: async (ctx, args) => {
    let quota;

    if (args.workspaceId) {
      quota = await ctx.db
        .query("quotas")
        .withIndex("by_workspace_and_resource", (q) =>
          q
            .eq("workspaceId", args.workspaceId)
            .eq("resourceType", args.resourceType)
        )
        .first();
    } else if (args.userId) {
      quota = await ctx.db
        .query("quotas")
        .withIndex("by_user_and_resource", (q) =>
          q.eq("userId", args.userId).eq("resourceType", args.resourceType)
        )
        .first();
    }

    if (!quota) {
      // No quota set, use default limits
      return getDefaultQuotaCheck(args.resourceType, args.quantity);
    }

    const remaining = quota.limit - quota.used;
    const allowed = args.quantity <= remaining;
    const percentUsed = (quota.used / quota.limit) * 100;

    return {
      allowed,
      used: quota.used,
      limit: quota.limit,
      remaining,
      percentUsed: Math.round(percentUsed),
      resetAt: quota.resetAt,
    };
  },
});

/**
 * Reset quota (for periodic quotas)
 */
export const resetQuota = mutation({
  args: {
    quotaId: v.id("quotas"),
  },
  handler: async (ctx, args) => {
    const quota = await ctx.db.get(args.quotaId);
    if (!quota) {
      throw new Error("Quota not found");
    }

    const now = Date.now();
    const resetAt =
      quota.period === "monthly"
        ? getNextMonthTimestamp()
        : quota.period === "daily"
        ? getNextDayTimestamp()
        : undefined;

    await ctx.db.patch(args.quotaId, {
      used: 0,
      resetAt,
      updatedAt: now,
    });

    return { success: true };
  },
});

/**
 * Reset all expired quotas (scheduled job)
 */
export const resetExpiredQuotas = mutation({
  args: {},
  handler: async (ctx) => {
    const now = Date.now();
    const allQuotas = await ctx.db.query("quotas").collect();

    let resetCount = 0;
    for (const quota of allQuotas) {
      if (quota.resetAt && quota.resetAt <= now) {
        const newResetAt =
          quota.period === "monthly"
            ? getNextMonthTimestamp()
            : quota.period === "daily"
            ? getNextDayTimestamp()
            : undefined;

        await ctx.db.patch(quota._id, {
          used: 0,
          resetAt: newResetAt,
          updatedAt: now,
        });

        resetCount++;
      }
    }

    return { resetCount };
  },
});

/**
 * Get quota usage percentage
 */
export const getQuotaUsagePercentage = query({
  args: {
    userId: v.optional(v.id("users")),
    workspaceId: v.optional(v.id("workspaces")),
  },
  handler: async (ctx, args) => {
    const quotas = await (async () => {
      if (args.workspaceId) {
        return await ctx.db
          .query("quotas")
          .withIndex("by_workspace", (q) =>
            q.eq("workspaceId", args.workspaceId)
          )
          .collect();
      } else if (args.userId) {
        return await ctx.db
          .query("quotas")
          .withIndex("by_user", (q) => q.eq("userId", args.userId))
          .collect();
      }
      return [];
    })();

    return quotas.map((quota) => ({
      resourceType: quota.resourceType,
      used: quota.used,
      limit: quota.limit,
      percentUsed: Math.round((quota.used / quota.limit) * 100),
      remaining: quota.limit - quota.used,
      resetAt: quota.resetAt,
    }));
  },
});

// ============================================================================
// HELPER FUNCTIONS
// ============================================================================

function getNextMonthTimestamp(): number {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth() + 1, 1).getTime();
}

function getNextDayTimestamp(): number {
  const now = new Date();
  return new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate() + 1
  ).getTime();
}

function getDefaultQuotaCheck(
  resourceType: string,
  quantity: number
): {
  allowed: boolean;
  used: number;
  limit: number;
  remaining: number;
  percentUsed: number;
} {
  // Default free tier limits
  const defaults: Record<string, number> = {
    storage: 1024 * 1024 * 1024, // 1GB
    documents: 100,
    queries: 1000,
    api_calls: 10000,
  };

  const limit = defaults[resourceType] || 0;

  return {
    allowed: quantity <= limit,
    used: 0,
    limit,
    remaining: limit,
    percentUsed: 0,
  };
}
