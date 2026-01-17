/**
 * Workflow Configuration for SAGE
 *
 * Implements durable document processing workflows using @convex-dev/workflow.
 * Workflows provide durability, automatic retries, and progress tracking for
 * multi-step document processing pipelines.
 *
 * Processing Pipeline:
 * 1. Parse - Extract text content from documents
 * 2. Chunk - Split content into semantic chunks
 * 3. Embed - Generate embeddings for each chunk
 * 4. Extract - Extract entities using LLM
 * 5. Build Graph - Create knowledge graph relationships
 */

import { WorkflowManager, vWorkflowId, type WorkflowId } from "@convex-dev/workflow";
import { components, internal, api } from "./_generated/api";
import {
  action,
  internalAction,
  internalMutation,
  mutation,
} from "./_generated/server";
import { v } from "convex/values";
import { Doc, Id } from "./_generated/dataModel";

// ============================================================================
// WORKFLOW MANAGER
// ============================================================================

/**
 * Create the workflow manager with the registered component
 */
export const workflowManager = new WorkflowManager(components.workflow);

// ============================================================================
// CONFIGURATION
// ============================================================================

const AI_SERVICE_URL = process.env.AI_SERVICE_URL || "http://localhost:8000";

// ============================================================================
// WORKFLOW STEP MUTATIONS
// ============================================================================

/**
 * Update document processing status
 */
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
        status:
          args.status === "failed"
            ? "failed"
            : args.status === "completed"
              ? "completed"
              : "running",
        updatedAt: Date.now(),
        result: args.stage ? { stage: args.stage } : undefined,
      });
    }

    if (Object.keys(updates).length > 0) {
      await ctx.db.patch(args.documentId, updates as Partial<Doc<"documents">>);
    }
  },
});

/**
 * Create a processing job record
 */
export const createProcessingJob = internalMutation({
  args: {
    documentId: v.id("documents"),
    workflowId: v.string(),
  },
  handler: async (ctx, args) => {
    const jobId = await ctx.db.insert("jobs", {
      documentId: args.documentId,
      jobType: "document_processing",
      status: "running",
      progress: 0,
      createdAt: Date.now(),
      updatedAt: Date.now(),
      result: { workflowId: args.workflowId },
    });

    // Update document status
    await ctx.db.patch(args.documentId, {
      status: "processing",
      processingStartedAt: Date.now(),
    });

    return jobId;
  },
});

/**
 * Mark processing job as complete
 */
export const completeProcessingJob = internalMutation({
  args: {
    documentId: v.id("documents"),
    result: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    // Find and update the running job
    const jobs = await ctx.db
      .query("jobs")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .filter((q) => q.eq(q.field("status"), "running"))
      .collect();

    for (const job of jobs) {
      await ctx.db.patch(job._id, {
        status: "completed",
        progress: 100,
        updatedAt: Date.now(),
        result: args.result,
      });
    }

    // Update document status
    await ctx.db.patch(args.documentId, {
      status: "completed",
      processingCompletedAt: Date.now(),
    });
  },
});

/**
 * Mark processing job as failed
 */
export const failProcessingJob = internalMutation({
  args: {
    documentId: v.id("documents"),
    error: v.string(),
  },
  handler: async (ctx, args) => {
    // Find and update the running job
    const jobs = await ctx.db
      .query("jobs")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .filter((q) => q.eq(q.field("status"), "running"))
      .collect();

    for (const job of jobs) {
      await ctx.db.patch(job._id, {
        status: "failed",
        updatedAt: Date.now(),
        error: args.error,
      });
    }

    // Update document status
    await ctx.db.patch(args.documentId, {
      status: "failed",
      error: args.error,
    });
  },
});

// ============================================================================
// WORKFLOW STEP ACTIONS
// ============================================================================

interface ParseResult {
  success: boolean;
  content?: string;
  error?: string;
}

/**
 * Parse document - extract text content
 */
export const parseDocument = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args): Promise<ParseResult> => {
    try {
      const document = await ctx.runQuery(api.documents.getDocument, {
        documentId: args.documentId,
      });

      if (!document) {
        return { success: false, error: "Document not found" };
      }

      // Get file URL if available
      let fileUrl: string | null = null;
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
        const errorText = await response.text();
        return { success: false, error: errorText };
      }

      const result = (await response.json()) as { content?: string };
      return { success: true, content: result.content };
    } catch (error) {
      return { success: false, error: String(error) };
    }
  },
});

interface ChunkResult {
  success: boolean;
  chunkCount?: number;
  error?: string;
}

/**
 * Chunk document - split into semantic chunks
 */
export const chunkDocument = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (_ctx, args): Promise<ChunkResult> => {
    try {
      const response = await fetch(`${AI_SERVICE_URL}/ingest/chunk`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: args.documentId,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        return { success: false, error: errorText };
      }

      const result = (await response.json()) as { chunk_count?: number };
      return { success: true, chunkCount: result.chunk_count };
    } catch (error) {
      return { success: false, error: String(error) };
    }
  },
});

interface EmbedResult {
  success: boolean;
  embeddingCount?: number;
  error?: string;
}

/**
 * Generate embeddings for document chunks
 */
export const generateEmbeddings = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (_ctx, args): Promise<EmbedResult> => {
    try {
      const response = await fetch(`${AI_SERVICE_URL}/ingest/embed`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: args.documentId,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        return { success: false, error: errorText };
      }

      const result = (await response.json()) as { embedding_count?: number };
      return { success: true, embeddingCount: result.embedding_count };
    } catch (error) {
      return { success: false, error: String(error) };
    }
  },
});

interface EntityResult {
  success: boolean;
  entityCount?: number;
  error?: string;
}

/**
 * Extract entities from document
 */
export const extractEntities = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (_ctx, args): Promise<EntityResult> => {
    try {
      const response = await fetch(
        `${AI_SERVICE_URL}/graph/extract-entities`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            document_id: args.documentId,
          }),
        }
      );

      if (!response.ok) {
        const errorText = await response.text();
        return { success: false, error: errorText };
      }

      const result = (await response.json()) as { entity_count?: number };
      return { success: true, entityCount: result.entity_count };
    } catch (error) {
      return { success: false, error: String(error) };
    }
  },
});

interface GraphResult {
  success: boolean;
  nodeCount?: number;
  relationshipCount?: number;
  error?: string;
}

/**
 * Build knowledge graph from document
 */
export const buildGraph = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (_ctx, args): Promise<GraphResult> => {
    try {
      const response = await fetch(`${AI_SERVICE_URL}/graph/build`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: args.documentId,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        return { success: false, error: errorText };
      }

      const result = (await response.json()) as {
        node_count?: number;
        relationship_count?: number;
      };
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
// DOCUMENT PROCESSING WORKFLOW
// ============================================================================

// Result type for the document processing workflow
interface WorkflowResult {
  success: boolean;
  documentId?: string;
  chunkCount?: number;
  stage?: string;
  error?: string;
}

/**
 * Document processing workflow definition
 * A durable, multi-step workflow that processes documents through the full pipeline
 */
export const documentProcessingWorkflow = workflowManager.define({
  args: {
    documentId: v.id("documents"),
    userId: v.string(),
    options: v.optional(
      v.object({
        skipEmbedding: v.optional(v.boolean()),
        skipEntityExtraction: v.optional(v.boolean()),
        skipGraphBuilding: v.optional(v.boolean()),
      })
    ),
  },
  handler: async (step, args): Promise<WorkflowResult> => {
    const { documentId, options } = args;

    // Step 1: Parse document
    await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
      documentId,
      stage: "parsing",
      progress: 10,
    });

    const parseResult: ParseResult = await step.runAction(
      internal.workflows.parseDocument,
      { documentId }
    );

    if (!parseResult.success) {
      await step.runMutation(internal.workflows.failProcessingJob, {
        documentId,
        error: parseResult.error || "Parsing failed",
      });
      return {
        success: false,
        stage: "parsing",
        error: parseResult.error,
      };
    }

    // Step 2: Chunk document
    await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
      documentId,
      stage: "chunking",
      progress: 30,
    });

    const chunkResult: ChunkResult = await step.runAction(
      internal.workflows.chunkDocument,
      { documentId }
    );

    if (!chunkResult.success) {
      await step.runMutation(internal.workflows.failProcessingJob, {
        documentId,
        error: chunkResult.error || "Chunking failed",
      });
      return {
        success: false,
        stage: "chunking",
        error: chunkResult.error,
      };
    }

    // Step 3: Generate embeddings (optional)
    if (!options?.skipEmbedding) {
      await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
        documentId,
        stage: "embedding",
        progress: 50,
      });

      const embedResult: EmbedResult = await step.runAction(
        internal.workflows.generateEmbeddings,
        { documentId }
      );

      if (!embedResult.success) {
        await step.runMutation(internal.workflows.failProcessingJob, {
          documentId,
          error: embedResult.error || "Embedding generation failed",
        });
        return {
          success: false,
          stage: "embedding",
          error: embedResult.error,
        };
      }
    }

    // Step 4: Extract entities (optional)
    if (!options?.skipEntityExtraction) {
      await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
        documentId,
        stage: "entity_extraction",
        progress: 70,
      });

      const entityResult = await step.runAction(
        internal.workflows.extractEntities,
        { documentId }
      );

      if (!entityResult.success) {
        // Entity extraction failure is non-fatal - continue with warning
        console.warn("Entity extraction failed:", entityResult.error);
      }
    }

    // Step 5: Build knowledge graph (optional)
    if (!options?.skipGraphBuilding) {
      await step.runMutation(internal.workflows.updateDocumentProcessingStatus, {
        documentId,
        stage: "graph_building",
        progress: 90,
      });

      const graphResult = await step.runAction(
        internal.workflows.buildGraph,
        { documentId }
      );

      if (!graphResult.success) {
        // Graph building failure is non-fatal - continue with warning
        console.warn("Graph building failed:", graphResult.error);
      }
    }

    // Mark as complete
    await step.runMutation(internal.workflows.completeProcessingJob, {
      documentId,
      result: {
        chunkCount: chunkResult.chunkCount,
        completedAt: Date.now(),
      },
    });

    return {
      success: true,
      documentId,
      chunkCount: chunkResult.chunkCount,
    };
  },
});

// ============================================================================
// PUBLIC WORKFLOW ACTIONS
// ============================================================================

interface StartWorkflowResult {
  success: boolean;
  workflowId: string | null;
  documentId?: Id<"documents">;
  message?: string;
  error?: string;
}

/**
 * Start document processing workflow
 */
export const startDocumentProcessing = mutation({
  args: {
    documentId: v.id("documents"),
    userId: v.string(),
    options: v.optional(
      v.object({
        skipEmbedding: v.optional(v.boolean()),
        skipEntityExtraction: v.optional(v.boolean()),
        skipGraphBuilding: v.optional(v.boolean()),
      })
    ),
  },
  handler: async (ctx, args): Promise<StartWorkflowResult> => {
    try {
      // Start the durable workflow
      const workflowId = await workflowManager.start(
        ctx,
        internal.workflows.documentProcessingWorkflow,
        {
          documentId: args.documentId,
          userId: args.userId,
          options: args.options,
        }
      );

      // Create job record (replicating logic from createProcessingJob)
      await ctx.db.insert("jobs", {
        documentId: args.documentId,
        jobType: "document_processing",
        status: "running",
        progress: 0,
        createdAt: Date.now(),
        updatedAt: Date.now(),
        result: { workflowId },
      });

      // Update document status
      await ctx.db.patch(args.documentId, {
        status: "processing",
        processingStartedAt: Date.now(),
      });

      return {
        success: true,
        workflowId,
        documentId: args.documentId,
        message: "Processing workflow started",
      };
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : "Failed to start workflow",
        workflowId: null,
      };
    }
  },
});

interface WorkflowStatusResult {
  status: string;
  progress?: number;
  stage?: string;
  error?: string;
  result?: unknown;
}

/**
 * Get workflow status
 */
export const getWorkflowStatus = action({
  args: {
    workflowId: vWorkflowId,
  },
  handler: async (ctx, args): Promise<WorkflowStatusResult> => {
    try {
      const status = await workflowManager.status(ctx, args.workflowId);

      if (!status) {
        return {
          status: "not_found",
          error: "Workflow not found",
        };
      }

      // Handle discriminated union based on status.type
      if (status.type === "completed") {
        return {
          status: status.type,
          result: status.result,
        };
      } else if (status.type === "failed") {
        return {
          status: status.type,
          error: status.error,
        };
      } else {
        // "inProgress" or "canceled"
        return {
          status: status.type,
        };
      }
    } catch (error) {
      return {
        status: "error",
        error: error instanceof Error ? error.message : "Status check failed",
      };
    }
  },
});

interface CancelWorkflowResult {
  success: boolean;
  error?: string;
}

/**
 * Cancel a running workflow
 */
export const cancelWorkflow = mutation({
  args: {
    workflowId: vWorkflowId,
  },
  handler: async (ctx, args): Promise<CancelWorkflowResult> => {
    try {
      await workflowManager.cancel(ctx, args.workflowId);
      return { success: true };
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : "Cancel failed",
      };
    }
  },
});

/**
 * Cleanup completed workflows older than the specified age
 */
export const cleanupOldWorkflows = mutation({
  args: {
    maxAgeMs: v.optional(v.number()), // Default: 7 days
  },
  handler: async (ctx, args): Promise<{ cleaned: number }> => {
    const maxAge = args.maxAgeMs ?? 7 * 24 * 60 * 60 * 1000; // 7 days default
    const cutoff = Date.now() - maxAge;

    // Find completed jobs older than cutoff
    // Note: We use the jobs table to track which workflows to clean up
    // This assumes all workflows we care about have a corresponding job record
    const jobs = await ctx.db
      .query("jobs")
      .filter((q) =>
        q.and(
          q.eq(q.field("status"), "completed"),
          q.lt(q.field("updatedAt"), cutoff)
        )
      )
      .collect();

    let cleaned = 0;

    for (const job of jobs) {
      const result = job.result as { workflowId?: string } | undefined;
      if (result && result.workflowId) {
        try {
          // Cast string to WorkflowId
          const workflowId = result.workflowId as WorkflowId;
          await workflowManager.cleanup(ctx, workflowId);
          cleaned++;
        } catch (error) {
          console.error(`Failed to cleanup workflow for job ${job._id}:`, error);
        }
      }
    }

    return { cleaned };
  },
});
