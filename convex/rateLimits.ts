/**
 * Rate Limiter Configuration for SAGE
 * Protects API endpoints and AI calls from abuse
 */

import { RateLimiter, MINUTE, HOUR, DAY } from "@convex-dev/rate-limiter";
import { components } from "./_generated/api";
import { mutation, query } from "./_generated/server";
import { v } from "convex/values";

// ============================================================================
// RATE LIMITER INITIALIZATION
// ============================================================================

export const rateLimiter = new RateLimiter(components.rateLimiter, {
  // AI query rate limits
  aiQuery: {
    kind: "token bucket",
    rate: 20,        // 20 queries
    period: MINUTE,  // per minute
    capacity: 30,    // burst capacity
  },
  
  // Document upload rate limits
  documentUpload: {
    kind: "token bucket",
    rate: 10,        // 10 uploads
    period: MINUTE,  // per minute
    capacity: 20,    // burst capacity
  },
  
  // Agent chat rate limits
  agentChat: {
    kind: "token bucket",
    rate: 30,        // 30 messages
    period: MINUTE,  // per minute
    capacity: 50,    // burst capacity
  },
  
  // Web search rate limits (more restrictive)
  webSearch: {
    kind: "token bucket",
    rate: 10,        // 10 searches
    period: MINUTE,  // per minute
    capacity: 15,    // burst capacity
  },
  
  // Graph queries
  graphQuery: {
    kind: "token bucket",
    rate: 50,        // 50 queries
    period: MINUTE,  // per minute
    capacity: 100,   // burst capacity
  },
  
  // Daily limits for free tier
  dailyAIQueries: {
    kind: "fixed window",
    rate: 100,       // 100 queries
    period: DAY,     // per day
  },
  
  dailyDocumentUploads: {
    kind: "fixed window",
    rate: 20,        // 20 uploads
    period: DAY,     // per day
  },
  
  // Hourly limits for API
  hourlyAPIRequests: {
    kind: "fixed window",
    rate: 500,       // 500 requests
    period: HOUR,    // per hour
  },
});

// ============================================================================
// RATE LIMIT CHECKS
// ============================================================================

/**
 * Check if a user can make an AI query
 */
export const checkAIQueryLimit = mutation({
  args: {
    userId: v.string(),
  },
  handler: async (ctx, args) => {
    const { ok, retryAt } = await rateLimiter.check(ctx, "aiQuery", {
      key: args.userId,
    });

    if (!ok) {
      return {
        allowed: false,
        retryAt,
        message: "Rate limit exceeded. Please wait before making more queries.",
      };
    }

    // Also check daily limit
    const { ok: dailyOk, retryAt: dailyRetryAt } = await rateLimiter.check(ctx, "dailyAIQueries", {
      key: args.userId,
    });

    if (!dailyOk) {
      return {
        allowed: false,
        retryAt: dailyRetryAt,
        message: "Daily query limit reached. Upgrade to Pro for unlimited queries.",
      };
    }

    return { allowed: true };
  },
});

/**
 * Consume rate limit tokens for AI query
 */
export const consumeAIQueryLimit = mutation({
  args: {
    userId: v.string(),
    tokens: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    await rateLimiter.limit(ctx, "aiQuery", {
      key: args.userId,
      count: args.tokens ?? 1,
      throws: true,
    });

    await rateLimiter.limit(ctx, "dailyAIQueries", {
      key: args.userId,
      count: args.tokens ?? 1,
      throws: true,
    });

    return { success: true };
  },
});

/**
 * Check if a user can upload documents
 */
export const checkUploadLimit = mutation({
  args: {
    userId: v.string(),
  },
  handler: async (ctx, args) => {
    const { ok, retryAt } = await rateLimiter.check(ctx, "documentUpload", {
      key: args.userId,
    });

    if (!ok) {
      return {
        allowed: false,
        retryAt,
        message: "Upload rate limit exceeded. Please wait before uploading more files.",
      };
    }

    const { ok: dailyOk, retryAt: dailyRetryAt } = await rateLimiter.check(ctx, "dailyDocumentUploads", {
      key: args.userId,
    });

    if (!dailyOk) {
      return {
        allowed: false,
        retryAt: dailyRetryAt,
        message: "Daily upload limit reached. Upgrade to Pro for more uploads.",
      };
    }

    return { allowed: true };
  },
});

/**
 * Consume upload rate limit
 */
export const consumeUploadLimit = mutation({
  args: {
    userId: v.string(),
  },
  handler: async (ctx, args) => {
    await rateLimiter.limit(ctx, "documentUpload", {
      key: args.userId,
      throws: true,
    });

    await rateLimiter.limit(ctx, "dailyDocumentUploads", {
      key: args.userId,
      throws: true,
    });

    return { success: true };
  },
});

/**
 * Check agent chat rate limit
 */
export const checkAgentChatLimit = mutation({
  args: {
    userId: v.string(),
  },
  handler: async (ctx, args) => {
    const { ok, retryAt } = await rateLimiter.check(ctx, "agentChat", {
      key: args.userId,
    });

    return {
      allowed: ok,
      retryAt: ok ? undefined : retryAt,
    };
  },
});

/**
 * Get rate limit status for a user
 */
export const getRateLimitStatus = query({
  args: {
    userId: v.string(),
  },
  handler: async (ctx, args) => {
    // Note: This is a simplified version - in production you'd track actual usage
    return {
      aiQueries: {
        limit: 20,
        period: "minute",
        remaining: 20, // Would need to track actual usage
      },
      dailyAIQueries: {
        limit: 100,
        period: "day",
        remaining: 100,
      },
      documentUploads: {
        limit: 10,
        period: "minute",
        remaining: 10,
      },
      dailyDocumentUploads: {
        limit: 20,
        period: "day",
        remaining: 20,
      },
    };
  },
});
