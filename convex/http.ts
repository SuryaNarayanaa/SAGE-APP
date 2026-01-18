import { httpRouter } from "convex/server";
import { httpAction } from "./_generated/server";
import { internal } from "./_generated/api";
import type { Id } from "./_generated/dataModel";

const http = httpRouter();

// Webhook secret for signature verification
// IMPORTANT: Set WEBHOOK_SECRET environment variable in production
const WEBHOOK_SECRET = process.env.WEBHOOK_SECRET || "dev-webhook-secret-change-in-production";

/**
 * Verify webhook signature using HMAC-SHA256
 */
function verifyWebhookSignature(payload: string, signature: string | null): boolean {
  if (!signature) {
    console.warn("No webhook signature provided");
    return false;
  }

  try {
    // Create HMAC signature
    const crypto = require("crypto");
    const expectedSignature = crypto
      .createHmac("sha256", WEBHOOK_SECRET)
      .update(payload)
      .digest("hex");

    // Timing-safe comparison to prevent timing attacks
    return crypto.timingSafeEqual(
      Buffer.from(signature),
      Buffer.from(expectedSignature)
    );
  } catch (error) {
    console.error("Signature verification error:", error);
    return false;
  }
}

/**
 * Webhook endpoint for Python AI service to report processing results
 */
http.route({
  path: "/webhook/processing-complete",
  method: "POST",
  handler: httpAction(async (ctx, request) => {
    try {
      // Get signature from header
      const signature = request.headers.get("X-Webhook-Signature");
      const payload = await request.text();

      // Verify signature
      if (!verifyWebhookSignature(payload, signature)) {
        console.error("Invalid webhook signature");
        return new Response(
          JSON.stringify({ error: "Invalid signature" }),
          {
            status: 401,
            headers: {
              "Content-Type": "application/json",
            },
          }
        );
      }

      // Parse verified payload
      const data = JSON.parse(payload);
      const { documentId, chunks, entities, status, error } = data;

      // Update document status
      await ctx.runMutation(internal.internal.updateDocumentStatus, {
        documentId: documentId as Id<"documents">,
        status,
        error,
      });

      // If successful, store chunks
      if (status === "completed" && chunks) {
        await ctx.runMutation(internal.internal.createChunks, {
          chunks,
        });
      }

      // If entities were extracted, store them
      if (entities && entities.length > 0) {
        await ctx.runMutation(internal.internal.createEntities, {
          entities,
        });
      }

      return new Response(JSON.stringify({ success: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      });
    } catch (error) {
      console.error("Webhook processing error:", error);
      return new Response(
        JSON.stringify({
          success: false,
          error: error instanceof Error ? error.message : "Unknown error",
        }),
        {
          status: 500,
          headers: {
            "Content-Type": "application/json",
          },
        }
      );
    }
  }),
});

/**
 * Webhook endpoint for job status updates
 */
http.route({
  path: "/webhook/job-status",
  method: "POST",
  handler: httpAction(async (ctx, request) => {
    try {
      // Get signature from header
      const signature = request.headers.get("X-Webhook-Signature");
      const payload = await request.text();

      // Verify signature
      if (!verifyWebhookSignature(payload, signature)) {
        console.error("Invalid webhook signature");
        return new Response(
          JSON.stringify({ error: "Invalid signature" }),
          {
            status: 401,
            headers: {
              "Content-Type": "application/json",
            },
          }
        );
      }

      // Parse verified payload
      const data = JSON.parse(payload);
      const { jobId, status, progress, error, result } = data;

      await ctx.runMutation(internal.internal.updateJobStatus, {
        jobId: jobId as Id<"jobs">,
        status,
        progress,
        error,
        result,
      });

      return new Response(JSON.stringify({ success: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      });
    } catch (error) {
      console.error("Job status webhook error:", error);
      return new Response(
        JSON.stringify({
          success: false,
          error: error instanceof Error ? error.message : "Unknown error",
        }),
        {
          status: 500,
          headers: {
            "Content-Type": "application/json",
          },
        }
      );
    }
  }),
});

/**
 * Health check endpoint
 */
http.route({
  path: "/health",
  method: "GET",
  handler: httpAction(async () => {
    return new Response(
      JSON.stringify({
        status: "healthy",
        timestamp: Date.now(),
      }),
      {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      }
    );
  }),
});

/**
 * Get document storage URL (for Python AI service to download files)
 */
http.route({
  path: "/files/url",
  method: "GET",
  handler: httpAction(async (ctx, request) => {
    try {
      const url = new URL(request.url);
      const storageId = url.searchParams.get("storageId");

      if (!storageId) {
        return new Response(
          JSON.stringify({ error: "storageId is required" }),
          {
            status: 400,
            headers: {
              "Content-Type": "application/json",
            },
          }
        );
      }

      const fileUrl = await ctx.storage.getUrl(storageId);

      return new Response(
        JSON.stringify({
          url: fileUrl,
        }),
        {
          status: 200,
          headers: {
            "Content-Type": "application/json",
          },
        }
      );
    } catch (error) {
      console.error("Get file URL error:", error);
      return new Response(
        JSON.stringify({
          error: error instanceof Error ? error.message : "Unknown error",
        }),
        {
          status: 500,
          headers: {
            "Content-Type": "application/json",
          },
        }
      );
    }
  }),
});

// CORS preflight handler
http.route({
  path: "/webhook/processing-complete",
  method: "OPTIONS",
  handler: httpAction(async () => {
    return new Response(null, {
      headers: new Headers({
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Max-Age": "86400",
      }),
    });
  }),
});

http.route({
  path: "/webhook/job-status",
  method: "OPTIONS",
  handler: httpAction(async () => {
    return new Response(null, {
      headers: new Headers({
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Max-Age": "86400",
      }),
    });
  }),
});

export default http;
