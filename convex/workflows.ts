/**
 * Workflow Configuration for SAGE
 * 
 * NOTE: This file is a placeholder for workflow integration.
 * The full workflow functionality requires:
 * 1. Running `npx convex dev` to generate types
 * 2. Proper component registration in convex.config.ts
 * 
 * Currently, document processing uses direct API calls.
 */

import { api } from "./_generated/api";
import { action, internalAction, internalMutation } from "./_generated/server";
import { v } from "convex/values";

// ============================================================================
// WORKFLOW STEP MUTATIONS
// ============================================================================

export const updateDocumentProcessingStatus = internalMutation({
  args: {
    documentId: v.id("documents"),
    status: v.optional(v.string()),
    stage: v.optional(v.string()),
    progress: v.optional(v.number()),
    error: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const updates: Record<string, unknown> = {};
    
    if (args.status) {
      updates.status = args.status;
    }
    
    if (args.error) {
      updates.error = args.error;
    }

    // Update job if exists
    const jobs = await ctx.db
      .query("jobs")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .filter((q) => q.eq(q.field("status"), "running"))
      .collect();

    for (const job of jobs) {
      await ctx.db.patch(job._id, {
        progress: args.progress,
        status: args.status === "failed" ? "failed" : args.status === "completed" ? "completed" : "running",
        updatedAt: Date.now(),
        result: args.stage ? { stage: args.stage } : undefined,
      });
    }

    if (Object.keys(updates).length > 0) {
      await ctx.db.patch(args.documentId, updates);
    }
  },
});

// ============================================================================
// WORKFLOW STEP ACTIONS
// ============================================================================

const AI_SERVICE_URL = "http://localhost:8000";

export const parseDocument = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    try {
      const document = await ctx.runQuery(api.documents.getDocument, {
        documentId: args.documentId,
      });

      if (!document) {
        return { success: false, error: "Document not found" };
      }

      // Get file URL if available
      let fileUrl = null;
      if (document.storageId) {
        fileUrl = await ctx.storage.getUrl(document.storageId);
      }

      // Call AI service to parse
      const response = await fetch(`${AI_SERVICE_URL}/ingest/parse`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: args.documentId,
          file_url: fileUrl,
          file_type: document.fileType,
          url: document.metadata?.url,
        }),
      });

      if (!response.ok) {
        const error = await response.text();
        return { success: false, error };
      }

      const result = await response.json();
      return { success: true, content: result.content };
    } catch (error) {
      return { success: false, error: String(error) };
    }
  },
});

export const chunkDocument = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (_ctx, args) => {
    try {
      const response = await fetch(`${AI_SERVICE_URL}/ingest/chunk`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: args.documentId,
        }),
      });

      if (!response.ok) {
        const error = await response.text();
        return { success: false, error };
      }

      const result = await response.json();
      return { success: true, chunkCount: result.chunk_count };
    } catch (error) {
      return { success: false, error: String(error) };
    }
  },
});

export const generateEmbeddings = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (_ctx, args) => {
    try {
      const response = await fetch(`${AI_SERVICE_URL}/ingest/embed`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: args.documentId,
        }),
      });

      if (!response.ok) {
        const error = await response.text();
        return { success: false, error };
      }

      const result = await response.json();
      return { success: true, embeddingCount: result.embedding_count };
    } catch (error) {
      return { success: false, error: String(error) };
    }
  },
});

export const extractEntities = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (_ctx, args) => {
    try {
      const response = await fetch(`${AI_SERVICE_URL}/graph/extract-entities`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: args.documentId,
        }),
      });

      if (!response.ok) {
        const error = await response.text();
        return { success: false, error };
      }

      const result = await response.json();
      return { success: true, entityCount: result.entity_count };
    } catch (error) {
      return { success: false, error: String(error) };
    }
  },
});

export const buildGraph = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (_ctx, args) => {
    try {
      const response = await fetch(`${AI_SERVICE_URL}/graph/build`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: args.documentId,
        }),
      });

      if (!response.ok) {
        const error = await response.text();
        return { success: false, error };
      }

      const result = await response.json();
      return { 
        success: true, 
        nodeCount: result.node_count,
        relationshipCount: result.relationship_count,
      };
    } catch (error) {
      return { success: false, error: String(error) };
    }
  },
});

// ============================================================================
// PUBLIC WORKFLOW ACTIONS (Simplified - Direct API Calls)
// ============================================================================

/**
 * Start document processing
 * Uses direct API call instead of workflow component
 */
export const startDocumentProcessing = action({
  args: {
    documentId: v.id("documents"),
    userId: v.string(),
    options: v.optional(v.object({
      skipEmbedding: v.optional(v.boolean()),
      skipEntityExtraction: v.optional(v.boolean()),
      skipGraphBuilding: v.optional(v.boolean()),
    })),
  },
  handler: async (_ctx, args) => {
    try {
      // Call AI service directly to start processing
      const response = await fetch(`${AI_SERVICE_URL}/ingest/process`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: args.documentId,
          user_id: args.userId,
          skip_embedding: args.options?.skipEmbedding,
          skip_entity_extraction: args.options?.skipEntityExtraction,
          skip_graph_building: args.options?.skipGraphBuilding,
        }),
      });

      if (!response.ok) {
        const error = await response.text();
        return { 
          success: false, 
          error,
          workflowId: null,
        };
      }

      const result = await response.json();
      return {
        success: true,
        workflowId: result.job_id || `workflow_${Date.now()}`,
        documentId: args.documentId,
        message: "Processing started",
      };
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : "Failed to start processing",
        workflowId: null,
      };
    }
  },
});

/**
 * Get workflow/job status
 */
export const getWorkflowStatus = action({
  args: {
    workflowId: v.string(),
  },
  handler: async (_ctx, args) => {
    try {
      const response = await fetch(
        `${AI_SERVICE_URL}/ingest/status/${args.workflowId}`
      );

      if (!response.ok) {
        return { 
          status: "unknown",
          error: "Could not fetch status",
        };
      }

      const result = await response.json();
      return {
        status: result.status,
        progress: result.progress,
        stage: result.stage,
        error: result.error,
      };
    } catch (error) {
      return {
        status: "unknown",
        error: error instanceof Error ? error.message : "Status check failed",
      };
    }
  },
});

/**
 * Cancel a running workflow/job
 */
export const cancelWorkflow = action({
  args: {
    workflowId: v.string(),
  },
  handler: async (_ctx, args) => {
    try {
      const response = await fetch(
        `${AI_SERVICE_URL}/ingest/cancel/${args.workflowId}`,
        { method: "POST" }
      );

      if (!response.ok) {
        return { success: false, error: "Could not cancel" };
      }

      return { success: true };
    } catch (error) {
      return { 
        success: false, 
        error: error instanceof Error ? error.message : "Cancel failed",
      };
    }
  },
});

// ============================================================================
// FUTURE: Full Workflow Integration
// ============================================================================
// 
// When @convex-dev/workflow is properly configured:
//
// import { WorkflowManager } from "@convex-dev/workflow";
// import { components } from "./_generated/api";
//
// export const workflow = new WorkflowManager(components.workflow);
//
// export const documentProcessingWorkflow = workflow.define({
//   args: { documentId: v.id("documents"), userId: v.string() },
//   handler: async (step, args) => {
//     await step.runMutation(internal.workflows.updateStatus, {...});
//     await step.runAction(internal.workflows.parseDocument, {...});
//     // ... more steps
//   },
// });
