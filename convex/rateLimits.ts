/**
 * Rate Limiter Configuration for SAGE
 *
 * Implements rate limiting for AI queries, document uploads, and agent chats
 * using the @convex-dev/rate-limiter component.
 *
 * Rate Limits:
 * - AI Queries: 20/minute, 100/day per user (token bucket with burst capacity)
 * - Document Uploads: 10/minute, 50/day per user
 * - Agent Chat: 30/minute per user
 */

import {
  RateLimiter,
  MINUTE,
  HOUR,
  DAY,
  type RateLimitConfig,
} from "@convex-dev/rate-limiter";
import { components } from "./_generated/api";
import { mutation, query } from "./_generated/server";
import { v } from "convex/values";

// ============================================================================
// RATE LIMITER CONFIGURATION
// ============================================================================

/**
 * Rate limit configurations for different operations
 * Using token bucket algorithm for burst capacity
 */
const rateLimitConfig = {
  // AI Query limits - allows short bursts but enforces overall rate
  aiQuery: {
    kind: "token bucket",
    rate: 20, // 20 requests per minute baseline
    period: MINUTE,
    capacity: 30, // Allow burst up to 30
  },

  // Daily AI query limit - stricter long-term limit
  aiQueryDaily: {
    kind: "token bucket",
    rate: 100, // 100 requests per day
    period: DAY,
    capacity: 120, // Allow slight overage
  },

  // Document upload limits
  documentUpload: {
    kind: "token bucket",
    rate: 10, // 10 uploads per minute
    period: MINUTE,
    capacity: 15, // Allow burst up to 15
  },

  // Daily document upload limit
  documentUploadDaily: {
    kind: "token bucket",
    rate: 50, // 50 uploads per day
    period: DAY,
    capacity: 60, // Allow slight overage
  },

  // Agent chat limits - more generous for interactive use
  agentChat: {
    kind: "token bucket",
    rate: 30, // 30 messages per minute
    period: MINUTE,
    capacity: 50, // Allow burst for rapid exchanges
  },

  // API request limits for external integrations
  apiRequest: {
    kind: "token bucket",
    rate: 60, // 60 requests per minute
    period: MINUTE,
    capacity: 100,
  },

  // Hourly API limit
  apiRequestHourly: {
    kind: "token bucket",
    rate: 1000, // 1000 requests per hour
    period: HOUR,
    capacity: 1200,
  },
} as const satisfies Record<string, RateLimitConfig>;

/**
 * Create the rate limiter instance with all configurations
 */
export const rateLimiter = new RateLimiter(components.rateLimiter, rateLimitConfig);

// ============================================================================
// AI QUERY RATE LIMITS
// ============================================================================

/**
 * Check if a user can make an AI query
 * Checks both per-minute and daily limits
 */
export const checkAIQueryLimit = mutation({
  args: {
    userId: v.string(),
  },
  handler: async (ctx, args) => {
    const { userId } = args;

    // Check per-minute limit
    const minuteLimit = await rateLimiter.check(ctx, "aiQuery", { key: userId });
    if (!minuteLimit.ok) {
      return {
        allowed: false,
        userId,
        reason: "rate_limit_exceeded",
        message: "Too many AI queries. Please wait a moment before trying again.",
        retryAfter: minuteLimit.retryAfter,
      };
    }

    // Check daily limit
    const dailyLimit = await rateLimiter.check(ctx, "aiQueryDaily", { key: userId });
    if (!dailyLimit.ok) {
      return {
        allowed: false,
        userId,
        reason: "daily_limit_exceeded",
        message: "Daily AI query limit reached. Your limit resets at midnight.",
        retryAfter: dailyLimit.retryAfter,
      };
    }

    return {
      allowed: true,
      userId,
    };
  },
});

/**
 * Consume rate limit tokens for AI query
 * Call this after a successful AI query
 */
export const consumeAIQueryLimit = mutation({
  args: {
    userId: v.string(),
    tokens: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const { userId, tokens = 1 } = args;

    try {
      // Consume from both limiters
      const minuteResult = await rateLimiter.limit(ctx, "aiQuery", {
        key: userId,
        count: tokens,
        throws: false,
      });

      const dailyResult = await rateLimiter.limit(ctx, "aiQueryDaily", {
        key: userId,
        count: tokens,
        throws: false,
      });

      if (!minuteResult.ok || !dailyResult.ok) {
        return {
          success: false,
          reason: !minuteResult.ok ? "minute_limit" : "daily_limit",
          retryAfter: !minuteResult.ok ? minuteResult.retryAfter : dailyResult.retryAfter,
        };
      }

      return { success: true };
    } catch (error) {
      console.error("Error consuming AI query limit:", error);
      return { success: false, reason: "error" };
    }
  },
});

// ============================================================================
// DOCUMENT UPLOAD RATE LIMITS
// ============================================================================

/**
 * Check if a user can upload documents
 */
export const checkUploadLimit = mutation({
  args: {
    userId: v.string(),
  },
  handler: async (ctx, args) => {
    const { userId } = args;

    // Check per-minute limit
    const minuteLimit = await rateLimiter.check(ctx, "documentUpload", { key: userId });
    if (!minuteLimit.ok) {
      return {
        allowed: false,
        userId,
        reason: "rate_limit_exceeded",
        message: "Too many uploads. Please wait a moment before trying again.",
        retryAfter: minuteLimit.retryAfter,
      };
    }

    // Check daily limit
    const dailyLimit = await rateLimiter.check(ctx, "documentUploadDaily", { key: userId });
    if (!dailyLimit.ok) {
      return {
        allowed: false,
        userId,
        reason: "daily_limit_exceeded",
        message: "Daily upload limit reached. Your limit resets at midnight.",
        retryAfter: dailyLimit.retryAfter,
      };
    }

    return {
      allowed: true,
      userId,
    };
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
    const { userId } = args;

    try {
      // Consume from both limiters
      const minuteResult = await rateLimiter.limit(ctx, "documentUpload", {
        key: userId,
        throws: false,
      });

      const dailyResult = await rateLimiter.limit(ctx, "documentUploadDaily", {
        key: userId,
        throws: false,
      });

      if (!minuteResult.ok || !dailyResult.ok) {
        return {
          success: false,
          reason: !minuteResult.ok ? "minute_limit" : "daily_limit",
          retryAfter: !minuteResult.ok ? minuteResult.retryAfter : dailyResult.retryAfter,
        };
      }

      return { success: true };
    } catch (error) {
      console.error("Error consuming upload limit:", error);
      return { success: false, reason: "error" };
    }
  },
});

// ============================================================================
// AGENT CHAT RATE LIMITS
// ============================================================================

/**
 * Check agent chat rate limit
 */
export const checkAgentChatLimit = mutation({
  args: {
    userId: v.string(),
  },
  handler: async (ctx, args) => {
    const { userId } = args;

    const result = await rateLimiter.check(ctx, "agentChat", { key: userId });

    if (!result.ok) {
      return {
        allowed: false,
        userId,
        reason: "rate_limit_exceeded",
        message: "Too many messages. Please slow down.",
        retryAfter: result.retryAfter,
      };
    }

    return {
      allowed: true,
      userId,
    };
  },
});

/**
 * Consume agent chat rate limit
 */
export const consumeAgentChatLimit = mutation({
  args: {
    userId: v.string(),
  },
  handler: async (ctx, args) => {
    const { userId } = args;

    try {
      const result = await rateLimiter.limit(ctx, "agentChat", {
        key: userId,
        throws: false,
      });

      if (!result.ok) {
        return {
          success: false,
          reason: "rate_limit_exceeded",
          retryAfter: result.retryAfter,
        };
      }

      return { success: true };
    } catch (error) {
      console.error("Error consuming agent chat limit:", error);
      return { success: false, reason: "error" };
    }
  },
});

// ============================================================================
// API REQUEST RATE LIMITS
// ============================================================================

/**
 * Check API request rate limit (for external API access)
 */
export const checkAPIRequestLimit = mutation({
  args: {
    apiKeyId: v.string(),
  },
  handler: async (ctx, args) => {
    const { apiKeyId } = args;

    // Check per-minute limit
    const minuteLimit = await rateLimiter.check(ctx, "apiRequest", { key: apiKeyId });
    if (!minuteLimit.ok) {
      return {
        allowed: false,
        reason: "rate_limit_exceeded",
        message: "API rate limit exceeded. Please slow down.",
        retryAfter: minuteLimit.retryAfter,
      };
    }

    // Check hourly limit
    const hourlyLimit = await rateLimiter.check(ctx, "apiRequestHourly", { key: apiKeyId });
    if (!hourlyLimit.ok) {
      return {
        allowed: false,
        reason: "hourly_limit_exceeded",
        message: "Hourly API limit reached.",
        retryAfter: hourlyLimit.retryAfter,
      };
    }

    return {
      allowed: true,
    };
  },
});

/**
 * Consume API request rate limit
 */
export const consumeAPIRequestLimit = mutation({
  args: {
    apiKeyId: v.string(),
  },
  handler: async (ctx, args) => {
    const { apiKeyId } = args;

    try {
      const minuteResult = await rateLimiter.limit(ctx, "apiRequest", {
        key: apiKeyId,
        throws: false,
      });

      const hourlyResult = await rateLimiter.limit(ctx, "apiRequestHourly", {
        key: apiKeyId,
        throws: false,
      });

      if (!minuteResult.ok || !hourlyResult.ok) {
        return {
          success: false,
          reason: !minuteResult.ok ? "minute_limit" : "hourly_limit",
          retryAfter: !minuteResult.ok ? minuteResult.retryAfter : hourlyResult.retryAfter,
        };
      }

      return { success: true };
    } catch (error) {
      console.error("Error consuming API request limit:", error);
      return { success: false, reason: "error" };
    }
  },
});

// ============================================================================
// RATE LIMIT STATUS
// ============================================================================

/**
 * Get rate limit status for a user
 * Returns current usage and remaining capacity for all limit types
 */
export const getRateLimitStatus = query({
  args: {
    userId: v.string(),
  },
  handler: async (_ctx, _args) => {
    // Note: The rate limiter component doesn't expose a direct way to query
    // remaining tokens in a query. This returns the configured limits.
    // Actual usage tracking would need to be done separately if needed.
    return {
      aiQueries: {
        limit: 20,
        period: "minute",
        burstCapacity: 30,
        dailyLimit: 100,
      },
      documentUploads: {
        limit: 10,
        period: "minute",
        burstCapacity: 15,
        dailyLimit: 50,
      },
      agentChat: {
        limit: 30,
        period: "minute",
        burstCapacity: 50,
      },
      apiRequests: {
        limit: 60,
        period: "minute",
        burstCapacity: 100,
        hourlyLimit: 1000,
      },
    };
  },
});

// ============================================================================
// UTILITY FUNCTIONS
// ============================================================================

/**
 * Reset rate limits for a specific user (admin function)
 * Note: The rate limiter uses automatic token replenishment,
 * so this is a placeholder for potential future functionality.
 */
export const resetRateLimits = mutation({
  args: {
    userId: v.string(),
    limitType: v.optional(v.string()),
  },
  handler: async (_ctx, args) => {
    // Rate limits auto-reset based on the token bucket algorithm
    // This mutation could be extended to manually adjust limits if needed
    console.log(`Rate limit reset requested for user ${args.userId}`, {
      limitType: args.limitType,
    });

    return {
      success: true,
      message: "Rate limits use automatic token replenishment. No manual reset needed.",
    };
  },
});
