/**
 * Pricing Plans Definition
 *
 * Defines all available subscription tiers and their quotas.
 * This is the single source of truth for plan limits.
 */

/**
 * Resource types that can be tracked and limited
 */
export type ResourceType = "documents" | "queries" | "storage" | "api_calls";

/**
 * Period for quota tracking
 */
export type QuotaPeriod = "daily" | "monthly" | "total";

/**
 * Quota definition for a single resource
 */
export interface QuotaLimit {
  limit: number | null; // null = unlimited
  period: QuotaPeriod;
}

/**
 * Plan tier definition
 */
export interface PlanTier {
  id: string;
  name: string;
  description: string;
  price: number | null; // Monthly price in cents, null = custom/contact sales
  stripePriceId: string | null; // Stripe Price ID for subscriptions
  quotas: Record<ResourceType, QuotaLimit>;
  features: string[];
}

/**
 * All available pricing plans
 */
export const PLANS: Record<string, PlanTier> = {
  free: {
    id: "free",
    name: "Free",
    description: "Perfect for trying out SAGE",
    price: 0,
    stripePriceId: null, // Free plan doesn't need Stripe
    quotas: {
      documents: { limit: 10, period: "total" },
      queries: { limit: 100, period: "monthly" },
      storage: { limit: 100 * 1024 * 1024, period: "total" }, // 100 MB
      api_calls: { limit: 1000, period: "monthly" },
    },
    features: [
      "10 documents",
      "100 queries/month",
      "100 MB storage",
      "Basic RAG queries",
      "Community support",
    ],
  },
  pro: {
    id: "pro",
    name: "Pro",
    description: "For professionals and small teams",
    price: 2900, // $29/month in cents
    stripePriceId: process.env.STRIPE_PRO_PRICE_ID || null,
    quotas: {
      documents: { limit: 1000, period: "total" },
      queries: { limit: 10000, period: "monthly" },
      storage: { limit: 10 * 1024 * 1024 * 1024, period: "total" }, // 10 GB
      api_calls: { limit: 100000, period: "monthly" },
    },
    features: [
      "1,000 documents",
      "10,000 queries/month",
      "10 GB storage",
      "Advanced RAG + Graph queries",
      "API access",
      "Priority support",
      "Team collaboration (up to 5)",
    ],
  },
  business: {
    id: "business",
    name: "Business",
    description: "For growing teams with advanced needs",
    price: 9900, // $99/month in cents
    stripePriceId: process.env.STRIPE_BUSINESS_PRICE_ID || null,
    quotas: {
      documents: { limit: 10000, period: "total" },
      queries: { limit: 100000, period: "monthly" },
      storage: { limit: 100 * 1024 * 1024 * 1024, period: "total" }, // 100 GB
      api_calls: { limit: 1000000, period: "monthly" },
    },
    features: [
      "10,000 documents",
      "100,000 queries/month",
      "100 GB storage",
      "All query modes",
      "Full API access",
      "Priority support",
      "Team collaboration (up to 20)",
      "Custom integrations",
      "Analytics dashboard",
    ],
  },
  enterprise: {
    id: "enterprise",
    name: "Enterprise",
    description: "Custom solutions for large organizations",
    price: null, // Custom pricing
    stripePriceId: null, // Custom
    quotas: {
      documents: { limit: null, period: "total" }, // Unlimited
      queries: { limit: null, period: "monthly" },
      storage: { limit: null, period: "total" },
      api_calls: { limit: null, period: "monthly" },
    },
    features: [
      "Unlimited documents",
      "Unlimited queries",
      "Unlimited storage",
      "All features",
      "Dedicated support",
      "SLA guarantee",
      "Custom integrations",
      "On-premise option",
      "SSO/SAML",
      "Audit logs",
    ],
  },
};

/**
 * Get plan by ID
 */
export function getPlan(planId: string): PlanTier | null {
  return PLANS[planId] || null;
}

/**
 * Get quota limit for a plan and resource type
 */
export function getQuotaLimit(
  planId: string,
  resourceType: ResourceType
): QuotaLimit | null {
  const plan = getPlan(planId);
  if (!plan) return null;
  return plan.quotas[resourceType] || null;
}

/**
 * Check if a plan is paid (requires Stripe subscription)
 */
export function isPaidPlan(planId: string): boolean {
  const plan = getPlan(planId);
  return plan !== null && plan.price !== null && plan.price > 0;
}

/**
 * Get all plan IDs in order of tier
 */
export function getPlanIds(): string[] {
  return ["free", "pro", "business", "enterprise"];
}

/**
 * Format bytes to human readable string
 */
export function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 Bytes";
  const k = 1024;
  const sizes = ["Bytes", "KB", "MB", "GB", "TB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
}

/**
 * Format number with commas
 */
export function formatNumber(num: number): string {
  return num.toLocaleString();
}

/**
 * Format price from cents to dollars
 */
export function formatPrice(cents: number | null): string {
  if (cents === null) return "Contact Sales";
  if (cents === 0) return "Free";
  return `$${(cents / 100).toFixed(0)}/month`;
}
