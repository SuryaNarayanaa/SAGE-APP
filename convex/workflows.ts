/**
 * Workflow Configuration for SAGE
 * Durable document processing workflows
 */

import { WorkflowManager } from "@convex-dev/workflow";
import { components, internal, api } from "./_generated/api";
import { action, internalAction, mutation, internalMutation } from "./_generated/server";
import { v } from "convex/values";

// ============================================================================
// WORKFLOW INITIALIZATION
// ============================================================================

export const workflow = new WorkflowManager(components.workflow);

// ============================================================================
// DOCUMENT PROCESSING WORKFLOW
// ============================================================================

/**
 * Complete document processing workflow
 * Handles: Upload -> Parse -> Chunk -> Embed -> Extract Entities -> Build Graph
 */
export const documentProcessingWorkflow = workflow.define({
  args: {
    documentId: v.id("documents"),
    userId: v.string(),
    options: v.optional(v.object({
      skipEmbedding: v.optional(v.boolean()),
      skipEntityExtraction: v.optional(v.boolean()),
      skipGraphBuilding: v.optional(v.boolean()),
    })),
  },
  handler: async (step, args) => {
    const { documentId, options } = args;

    // Step 1: Update status to processing
    await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
      documentId,
      status: "processing",
      stage: "parsing",
      progress: 0,
    });

    // Step 2: Parse document
    const parseResult = await step.runAction(internal.workflows.parseDocument, {
      documentId,
    });

    if (!parseResult.success) {
      await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
        documentId,
        status: "failed",
        error: parseResult.error,
      });
      return { success: false, error: parseResult.error };
    }

    await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
      documentId,
      stage: "chunking",
      progress: 25,
    });

    // Step 3: Chunk document
    const chunkResult = await step.runAction(internal.workflows.chunkDocument, {
      documentId,
    });

    if (!chunkResult.success) {
      await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
        documentId,
        status: "failed",
        error: chunkResult.error,
      });
      return { success: false, error: chunkResult.error };
    }

    await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
      documentId,
      stage: "embedding",
      progress: 50,
    });

    // Step 4: Generate embeddings (optional)
    if (!options?.skipEmbedding) {
      const embedResult = await step.runAction(internal.workflows.generateEmbeddings, {
        documentId,
      });

      if (!embedResult.success) {
        console.warn("Embedding failed, continuing...", embedResult.error);
      }
    }

    await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
      documentId,
      stage: "entities",
      progress: 70,
    });

    // Step 5: Extract entities (optional)
    if (!options?.skipEntityExtraction) {
      const entityResult = await step.runAction(internal.workflows.extractEntities, {
        documentId,
      });

      if (!entityResult.success) {
        console.warn("Entity extraction failed, continuing...", entityResult.error);
      }
    }

    await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
      documentId,
      stage: "graph",
      progress: 85,
    });

    // Step 6: Build knowledge graph (optional)
    if (!options?.skipGraphBuilding) {
      const graphResult = await step.runAction(internal.workflows.buildGraph, {
        documentId,
      });

      if (!graphResult.success) {
        console.warn("Graph building failed, continuing...", graphResult.error);
      }
    }

    // Step 7: Complete
    await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
      documentId,
      status: "completed",
      stage: "complete",
      progress: 100,
    });

    return {
      success: true,
      documentId,
      chunkCount: chunkResult.chunkCount,
    };
  },
});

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
    const updates: any = {};
    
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
  handler: async (ctx, args) => {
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
  handler: async (ctx, args) => {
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
  handler: async (ctx, args) => {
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
  handler: async (ctx, args) => {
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
// PUBLIC WORKFLOW ACTIONS
// ============================================================================

/**
 * Start document processing workflow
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
  handler: async (ctx, args) => {
    // Create job record
    await ctx.runMutation(internal.internal.createJob, {
      documentId: args.documentId,
      jobType: "full_processing",
      progress: 0,
    });

    // Start the workflow
    const workflowId = await workflow.start(ctx, documentProcessingWorkflow, {
      documentId: args.documentId,
      userId: args.userId,
      options: args.options,
    });

    return {
      workflowId,
      documentId: args.documentId,
      message: "Processing started",
    };
  },
});

/**
 * Get workflow status
 */
export const getWorkflowStatus = action({
  args: {
    workflowId: v.string(),
  },
  handler: async (ctx, args) => {
    const status = await workflow.status(ctx, args.workflowId);
    return status;
  },
});

/**
 * Cancel a running workflow
 */
export const cancelWorkflow = action({
  args: {
    workflowId: v.string(),
  },
  handler: async (ctx, args) => {
    await workflow.cancel(ctx, args.workflowId);
    return { success: true };
  },
});
