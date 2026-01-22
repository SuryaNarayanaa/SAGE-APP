/**
 * Stripe Integration Functions
 *
 * Handles subscription management, checkout, and webhook processing.
 */

import { v } from "convex/values";
import { action, internalMutation, mutation, query } from "../_generated/server";
import { internal, api } from "../_generated/api";
import { PLANS, isPaidPlan } from "./plans";

// Stripe Price IDs - these should be set in environment variables
const STRIPE_PRICE_IDS: Record<string, string> = {
  pro: process.env.STRIPE_PRO_PRICE_ID || "price_pro_placeholder",
  business: process.env.STRIPE_BUSINESS_PRICE_ID || "price_business_placeholder",
};

/**
 * Create a Stripe checkout session for upgrading to a paid plan.
 *
 * Returns the checkout URL to redirect the user to.
 */
export const createCheckoutSession = action({
  args: {
    userId: v.id("users"),
    workspaceId: v.id("workspaces"),
    plan: v.string(), // "pro" or "business"
    successUrl: v.optional(v.string()),
    cancelUrl: v.optional(v.string()),
  },
  handler: async (ctx, args): Promise<{ url: string }> => {
    // Validate plan
    if (!["pro", "business"].includes(args.plan)) {
      throw new Error("Invalid plan. Choose 'pro' or 'business'.");
    }

    // Get user and workspace
    const user = await ctx.runQuery(api.users.get, { id: args.userId });
    if (!user) {
      throw new Error("User not found");
    }

    const workspace = await ctx.runQuery(api.workspaces.getCurrent, {
      userId: args.userId,
    });
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    // Verify user is workspace owner
    if (workspace.ownerId !== args.userId) {
      throw new Error("Only workspace owner can manage billing");
    }

    // Get or create Stripe customer
    let stripeCustomerId = user.stripeCustomerId;
    if (!stripeCustomerId) {
      // Create Stripe customer via API call
      stripeCustomerId = await createStripeCustomer(user.email!, user.name!);

      // Store customer ID
      await ctx.runMutation(internal.billing.stripe.updateStripeCustomerId, {
        userId: args.userId,
        stripeCustomerId,
      });
    }

    // Create checkout session
    const priceId = STRIPE_PRICE_IDS[args.plan];
    const baseUrl = process.env.SITE_URL || "http://localhost:5173";

    const session = await createStripeCheckoutSession({
      customerId: stripeCustomerId,
      priceId,
      successUrl: args.successUrl || `${baseUrl}/settings/billing?success=true`,
      cancelUrl: args.cancelUrl || `${baseUrl}/settings/billing?canceled=true`,
      metadata: {
        userId: args.userId,
        workspaceId: args.workspaceId,
        plan: args.plan,
      },
    });

    return { url: session.url };
  },
});

/**
 * Create a Stripe customer portal session for managing subscription.
 */
export const createPortalSession = action({
  args: {
    userId: v.id("users"),
    returnUrl: v.optional(v.string()),
  },
  handler: async (ctx, args): Promise<{ url: string }> => {
    const user = await ctx.runQuery(api.users.get, { id: args.userId });
    if (!user || !user.stripeCustomerId) {
      throw new Error("No active subscription found");
    }

    const baseUrl = process.env.SITE_URL || "http://localhost:5173";
    const returnUrl = args.returnUrl || `${baseUrl}/settings/billing`;

    const session = await createStripePortalSession(
      user.stripeCustomerId,
      returnUrl
    );

    return { url: session.url };
  },
});

/**
 * Internal mutation to update user's Stripe customer ID.
 */
export const updateStripeCustomerId = internalMutation({
  args: {
    userId: v.id("users"),
    stripeCustomerId: v.string(),
  },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.userId, {
      stripeCustomerId: args.stripeCustomerId,
    } as any); // Type assertion needed for dynamic field
  },
});

/**
 * Handle successful checkout - upgrade workspace plan.
 */
export const handleCheckoutComplete = internalMutation({
  args: {
    workspaceId: v.id("workspaces"),
    plan: v.string(),
    stripeSubscriptionId: v.string(),
    stripePriceId: v.string(),
    currentPeriodEnd: v.number(),
  },
  handler: async (ctx, args) => {
    // Update workspace plan
    await ctx.db.patch(args.workspaceId, {
      plan: args.plan as "free" | "pro" | "enterprise",
      stripeSubscriptionId: args.stripeSubscriptionId,
      stripePriceId: args.stripePriceId,
      subscriptionCurrentPeriodEnd: args.currentPeriodEnd,
    } as any);

    // Update quotas for new plan
    await ctx.scheduler.runAfter(
      0,
      internal.billing.quotas.updateQuotasForPlan,
      {
        workspaceId: args.workspaceId,
        newPlan: args.plan,
      }
    );

    // Get workspace owner to send notification
    const workspace = await ctx.db.get(args.workspaceId);
    if (workspace) {
      await ctx.db.insert("notifications", {
        userId: workspace.ownerId,
        type: "subscription_updated",
        title: "Plan Upgraded",
        message: `Your workspace has been upgraded to the ${PLANS[args.plan]?.name || args.plan} plan.`,
        isRead: false,
        createdAt: Date.now(),
      });
    }
  },
});

/**
 * Handle subscription payment success.
 */
export const handlePaymentSuccess = internalMutation({
  args: {
    workspaceId: v.id("workspaces"),
    amountPaid: v.number(),
    invoiceId: v.string(),
  },
  handler: async (ctx, args) => {
    // Log payment in activity log
    const workspace = await ctx.db.get(args.workspaceId);
    if (workspace) {
      await ctx.db.insert("activityLog", {
        userId: workspace.ownerId,
        workspaceId: args.workspaceId,
        action: "payment_success",
        resourceType: "billing",
        resourceId: args.invoiceId,
        metadata: {
          amountPaid: args.amountPaid,
        },
        timestamp: Date.now(),
      });
    }
  },
});

/**
 * Handle subscription payment failure.
 */
export const handlePaymentFailed = internalMutation({
  args: {
    workspaceId: v.id("workspaces"),
    invoiceId: v.string(),
    failureReason: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const workspace = await ctx.db.get(args.workspaceId);
    if (workspace) {
      // Notify workspace owner
      await ctx.db.insert("notifications", {
        userId: workspace.ownerId,
        type: "payment_failed",
        title: "Payment Failed",
        message:
          "Your subscription payment failed. Please update your payment method to avoid service interruption.",
        link: "/settings/billing",
        isRead: false,
        createdAt: Date.now(),
      });

      // Log the event
      await ctx.db.insert("activityLog", {
        userId: workspace.ownerId,
        workspaceId: args.workspaceId,
        action: "payment_failed",
        resourceType: "billing",
        resourceId: args.invoiceId,
        metadata: {
          reason: args.failureReason,
        },
        timestamp: Date.now(),
      });
    }
  },
});

/**
 * Handle subscription cancellation.
 */
export const handleSubscriptionCanceled = internalMutation({
  args: {
    workspaceId: v.id("workspaces"),
    subscriptionId: v.string(),
  },
  handler: async (ctx, args) => {
    // Downgrade to free plan
    await ctx.db.patch(args.workspaceId, {
      plan: "free",
      stripeSubscriptionId: undefined,
      stripePriceId: undefined,
      subscriptionCurrentPeriodEnd: undefined,
    } as any);

    // Update quotas
    await ctx.scheduler.runAfter(
      0,
      internal.billing.quotas.updateQuotasForPlan,
      {
        workspaceId: args.workspaceId,
        newPlan: "free",
      }
    );

    const workspace = await ctx.db.get(args.workspaceId);
    if (workspace) {
      await ctx.db.insert("notifications", {
        userId: workspace.ownerId,
        type: "subscription_canceled",
        title: "Subscription Canceled",
        message:
          "Your subscription has been canceled. Your workspace has been downgraded to the Free plan.",
        isRead: false,
        createdAt: Date.now(),
      });
    }
  },
});

/**
 * Get subscription status for a workspace.
 */
export const getSubscriptionStatus = query({
  args: {
    workspaceId: v.id("workspaces"),
  },
  handler: async (ctx, args) => {
    const workspace = await ctx.db.get(args.workspaceId);
    if (!workspace) {
      throw new Error("Workspace not found");
    }

    const plan = PLANS[workspace.plan];

    return {
      plan: workspace.plan,
      planName: plan?.name || workspace.plan,
      price: plan?.price || 0,
      features: plan?.features || [],
      isPaid: isPaidPlan(workspace.plan),
      stripeSubscriptionId: (workspace as any).stripeSubscriptionId || null,
      currentPeriodEnd:
        (workspace as any).subscriptionCurrentPeriodEnd || null,
    };
  },
});

// ============================================================================
// STRIPE API HELPERS (These would typically call Stripe's API)
// ============================================================================

/**
 * Create a Stripe customer.
 * In production, this calls the Stripe API.
 */
async function createStripeCustomer(
  email: string,
  name: string
): Promise<string> {
  // In production, use the Stripe SDK:
  // const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!);
  // const customer = await stripe.customers.create({ email, name });
  // return customer.id;

  // For now, return a placeholder
  console.log(`[Stripe] Would create customer: ${email}, ${name}`);
  return `cus_${Date.now()}_placeholder`;
}

/**
 * Create a Stripe checkout session.
 */
async function createStripeCheckoutSession(params: {
  customerId: string;
  priceId: string;
  successUrl: string;
  cancelUrl: string;
  metadata: Record<string, string>;
}): Promise<{ url: string }> {
  // In production, use the Stripe SDK:
  // const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!);
  // const session = await stripe.checkout.sessions.create({
  //   customer: params.customerId,
  //   mode: "subscription",
  //   line_items: [{ price: params.priceId, quantity: 1 }],
  //   success_url: params.successUrl,
  //   cancel_url: params.cancelUrl,
  //   metadata: params.metadata,
  // });
  // return { url: session.url! };

  // For now, return a placeholder URL
  console.log(`[Stripe] Would create checkout session:`, params);
  return {
    url: `${params.successUrl}?session_id=placeholder_${Date.now()}`,
  };
}

/**
 * Create a Stripe billing portal session.
 */
async function createStripePortalSession(
  customerId: string,
  returnUrl: string
): Promise<{ url: string }> {
  // In production, use the Stripe SDK:
  // const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!);
  // const session = await stripe.billingPortal.sessions.create({
  //   customer: customerId,
  //   return_url: returnUrl,
  // });
  // return { url: session.url };

  // For now, return a placeholder URL
  console.log(`[Stripe] Would create portal session for: ${customerId}`);
  return { url: returnUrl };
}
