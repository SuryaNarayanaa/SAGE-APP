import { v } from "convex/values";
import { action, internalAction } from "./_generated/server";
import { internal, api } from "./_generated/api";
import type { Id } from "./_generated/dataModel";
import { getAIServiceUrl } from "./config";

async function buildWebhookHeaders(payload: string): Promise<Record<string, string>> {
  const secret = process.env.WEBHOOK_SECRET?.trim();
  if (!secret) {
    throw new Error("WEBHOOK_SECRET is not configured");
  }

  const data = new TextEncoder().encode(payload);
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const signature = await crypto.subtle.sign("HMAC", key, data);
  const hex = Array.from(new Uint8Array(signature))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");

  return {
    "Content-Type": "application/json",
    "X-Webhook-Signature": hex,
  };
}

async function buildInternalAuthHeaders(
  userId: string,
  workspaceId?: string,
): Promise<Record<string, string>> {
  const secret = process.env.WEBHOOK_SECRET?.trim();
  if (!secret) {
    throw new Error("WEBHOOK_SECRET is not configured");
  }

  const payload = `${userId}:${workspaceId ?? ""}`;
  const data = new TextEncoder().encode(payload);
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const signature = await crypto.subtle.sign("HMAC", key, data);
  const hex = Array.from(new Uint8Array(signature))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");

  return {
    "X-Sage-Internal-User": userId,
    ...(workspaceId ? { "X-Sage-Internal-Workspace": workspaceId } : {}),
    "X-Sage-Internal-Signature": hex,
  };
}

// Type definitions for AI service responses
interface ProcessUrlResponse {
  success: boolean;
  message?: string;
  chunk_count?: number;
  entity_count?: number;
}

interface TriggerProcessingResult {
  success: boolean;
  jobId?: string;
  documentId: string;
  message?: string;
  chunkCount?: number;
  entityCount?: number;
}

/**
 * Trigger document processing in Python AI service
 */
export const triggerDocumentProcessing = action({
  args: {
    documentId: v.id("documents"),
    processingType: v.optional(v.string()), // "full", "parsing", "embedding", "entities"
  },
  handler: async (ctx, args): Promise<TriggerProcessingResult> => {
    try {
      const aiServiceUrl = getAIServiceUrl();
      // Get document details
      const document = await ctx.runQuery(api.documents.getDocument, {
        documentId: args.documentId,
      });

      if (!document) {
        throw new Error("Document not found");
      }

      // Update status to processing
      await ctx.runMutation(api.documents.updateStatus, {
        documentId: args.documentId,
        status: "processing",
      });

      // For URL-based documents (web, youtube), use process-url endpoint
      if (document.fileType === "web" || document.fileType === "youtube") {
        const url: string | undefined = document.metadata?.url;
        if (!url) {
          throw new Error("URL not found in document metadata");
        }
        const authHeaders = await buildInternalAuthHeaders(
          document.userId,
          document.workspaceId,
        );

        const response: Response = await fetch(`${aiServiceUrl}/api/process-url`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...authHeaders,
          },
          body: JSON.stringify({
            url,
            document_id: args.documentId,
          }),
        });

        if (!response.ok) {
          const errorText = await response.text();
          throw new Error(`AI service error: ${errorText}`);
        }

        const result: ProcessUrlResponse = await response.json();

        // Update document status
        await ctx.runMutation(api.documents.updateStatus, {
          documentId: args.documentId,
          status: result.success ? "completed" : "failed",
          error: result.success ? undefined : result.message,
        });

        return {
          success: result.success,
          documentId: args.documentId,
          message: result.message,
          chunkCount: result.chunk_count,
          entityCount: result.entity_count,
        };
      }

      // For file-based documents
      if (!document.storageId) {
        throw new Error("Document has no storage ID");
      }

      // Get file URL from storage
      const fileUrl = await ctx.storage.getUrl(document.storageId);

      if (!fileUrl) {
        throw new Error("Could not get file URL");
      }

      // Create processing job
      const jobId: string = await ctx.runMutation(internal.internal.createJob, {
        documentId: args.documentId,
        jobType: args.processingType || "full",
        progress: 0,
      });
      const authHeaders = await buildInternalAuthHeaders(
        document.userId,
        document.workspaceId,
      );

      // Call Python AI service with the file URL
      const response = await fetch(`${aiServiceUrl}/api/process`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...authHeaders,
        },
        body: JSON.stringify({
          storage_id: document.storageId,
          document_id: args.documentId,
          filename: document.filename,
          file_type: document.fileType,
          file_url: fileUrl,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`AI service error: ${errorText}`);
      }

      await response.json();
      await ctx.runMutation(internal.internal.updateJobStatus, {
        jobId: jobId as any,
        status: "running",
        progress: 10,
      });

      return {
        success: true,
        jobId,
        documentId: args.documentId,
        message: "Processing started",
      };
    } catch (error) {
      console.error("Error triggering document processing:", error);
      
      // Update document status to failed
      await ctx.runMutation(api.documents.updateStatus, {
        documentId: args.documentId,
        status: "failed",
        error: error instanceof Error ? error.message : "Unknown error",
      });

      throw error;
    }
  },
});

/**
 * Query the AI service for an answer
 */
export const queryAI = action({
  args: {
    userId: v.string(),
    question: v.string(),
    documentIds: v.optional(v.array(v.id("documents"))),
    useWebSearch: v.optional(v.boolean()),
    strictGrounding: v.optional(v.boolean()),
  },
  handler: async (_ctx, args) => {
    try {
      const aiServiceUrl = getAIServiceUrl();
      const authHeaders = await buildInternalAuthHeaders(args.userId);
      // Call Python AI service for answer generation
      const response = await fetch(`${aiServiceUrl}/query/ask`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...authHeaders,
        },
        body: JSON.stringify({
          question: args.question,
          document_ids: args.documentIds?.map(id => id.toString()),
          use_web_search: args.useWebSearch ?? true,
          strict_grounding: args.strictGrounding ?? false,
          max_contexts: 10,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`AI service error: ${errorText}`);
      }

      const result = await response.json();

      // Format response
      return {
        answer: result.answer,
        citations: result.citations?.map((c: any) => ({
          sourceType: c.source_type,
          sourceFile: c.snippet?.substring(0, 50) || "Source",
          snippet: c.snippet,
          pageNumber: c.page_number,
          timestampStart: c.timestamp_start,
          timestampEnd: c.timestamp_end,
          url: c.url,
        })) || [],
        confidence: result.confidence,
        webAnswer: result.web_answer,
        answerMode: result.answer_mode,
        grounded: result.grounded,
      };
    } catch (error) {
      console.error("Error querying AI:", error);
      throw error;
    }
  },
});

/**
 * Stream query response from AI service
 */
export const queryAIStream = action({
  args: {
    question: v.string(),
    documentIds: v.optional(v.array(v.id("documents"))),
    useWebSearch: v.optional(v.boolean()),
    strictGrounding: v.optional(v.boolean()),
  },
  handler: async (_ctx, args) => {
    const aiServiceUrl = getAIServiceUrl();
    // Note: Convex actions don't support streaming responses directly
    // For streaming, the frontend should call the AI service directly
    // This action returns the endpoint URL for the frontend to use
    return {
      streamUrl: `${aiServiceUrl}/query/ask-stream`,
      params: {
        question: args.question,
        document_ids: args.documentIds?.map(id => id.toString()),
        use_web_search: args.useWebSearch ?? true,
        strict_grounding: args.strictGrounding ?? false,
      },
    };
  },
});

/**
 * Search documents without generating an answer
 */
export const searchDocuments = action({
  args: {
    query: v.string(),
    searchType: v.optional(v.string()), // "vector", "graph", "web", "hybrid"
    topK: v.optional(v.number()),
    documentIds: v.optional(v.array(v.id("documents"))),
  },
  handler: async (_ctx, args) => {
    try {
      const aiServiceUrl = getAIServiceUrl();
      const response = await fetch(`${aiServiceUrl}/query/search`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          query: args.query,
          search_type: args.searchType || "hybrid",
          top_k: args.topK || 10,
          document_ids: args.documentIds?.map(id => id.toString()),
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`AI service error: ${errorText}`);
      }

      return await response.json();
    } catch (error) {
      console.error("Error searching documents:", error);
      throw error;
    }
  },
});

// Type for chunk data
interface ChunkData {
  _id: string;
  content: string;
}

// Type for entity extraction response
interface EntityExtractionResponse {
  entities?: Array<{
    name: string;
    type: string;
    chunk_ids?: string[];
  }>;
}

interface ExtractEntitiesResult {
  success: boolean;
  entityCount: number;
}

/**
 * Extract entities from a document using AI
 */
export const extractEntities = internalAction({
  args: {
    documentId: v.id("documents"),
    chunkIds: v.optional(v.array(v.id("chunks"))),
  },
  handler: async (ctx, args): Promise<ExtractEntitiesResult> => {
    try {
      const aiServiceUrl = getAIServiceUrl();
      // Get document and chunks
      const document = await ctx.runQuery(api.documents.getDocument, {
        documentId: args.documentId,
      });

      if (!document) {
        throw new Error("Document not found");
      }

      const chunks: ChunkData[] = await ctx.runQuery(api.chunks.getDocumentChunks, {
        documentId: args.documentId,
      });

      // Call Python AI service for entity extraction
      const response: Response = await fetch(`${aiServiceUrl}/graph/extract-entities`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          document_id: args.documentId,
          chunks: chunks.map((chunk: ChunkData) => ({
            id: chunk._id,
            content: chunk.content,
          })),
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`AI service error: ${errorText}`);
      }

      const result: EntityExtractionResponse = await response.json();

      // Store extracted entities
      if (result.entities && result.entities.length > 0) {
        await ctx.runMutation(internal.internal.createEntities, {
          entities: result.entities.map((e) => ({
            name: e.name,
            entityType: e.type,
            documentId: args.documentId,
            chunkIds: (e.chunk_ids || []).map((id) => id as Id<"chunks">),
          })),
        });
      }

      return {
        success: true,
        entityCount: result.entities?.length || 0,
      };
    } catch (error) {
      console.error("Error extracting entities:", error);
      throw error;
    }
  },
});

/**
 * Build knowledge graph for a document
 */
export const buildKnowledgeGraph = internalAction({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    try {
      const aiServiceUrl = getAIServiceUrl();
      const jobId = await ctx.runMutation(internal.internal.createJob, {
        documentId: args.documentId,
        jobType: "graph_building",
        progress: 0,
      });

      // Call Python AI service to build knowledge graph
      const response = await fetch(`${aiServiceUrl}/graph/build`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          document_id: args.documentId,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`AI service error: ${errorText}`);
      }

      const result = await response.json();

      await ctx.runMutation(internal.internal.completeJob, {
        jobId,
        result,
      });

      return {
        success: true,
        nodeCount: result.node_count,
        relationshipCount: result.relationship_count,
      };
    } catch (error) {
      console.error("Error building knowledge graph:", error);
      throw error;
    }
  },
});

/**
 * Get graph visualization data
 */
export const getGraphVisualization = action({
  args: {
    documentId: v.optional(v.id("documents")),
    depth: v.optional(v.number()),
  },
  handler: async (_ctx, args) => {
    try {
      const params = new URLSearchParams();
      if (args.documentId) params.append("document_id", args.documentId);
      if (args.depth) params.append("depth", args.depth.toString());

      const aiServiceUrl = getAIServiceUrl();
      const response = await fetch(`${aiServiceUrl}/graph/visualize?${params}`, {
        method: "GET",
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`AI service error: ${errorText}`);
      }

      return await response.json();
    } catch (error) {
      console.error("Error getting graph visualization:", error);
      throw error;
    }
  },
});

/**
 * Health check for AI service
 */
export const checkAIServiceHealth = action({
  args: {},
  handler: async () => {
    try {
      const response = await fetch(`${getAIServiceUrl()}/health`, {
        method: "GET",
      });

      if (!response.ok) {
        return {
          healthy: false,
          error: `AI service returned status ${response.status}`,
        };
      }

      const result = await response.json();

      return {
        healthy: true,
        ...result,
      };
    } catch (error) {
      return {
        healthy: false,
        error: error instanceof Error ? error.message : "Unknown error",
      };
    }
  },
});

/**
 * Delete document data from AI service (Neo4j knowledge graph)
 * This is called after a document is deleted from Convex to clean up graph data
 */
export const deleteFromAIService = internalAction({
  args: {
    documentId: v.string(),
  },
  handler: async (_ctx, args) => {
    try {
      const payload = JSON.stringify({
        document_id: args.documentId,
      });
      const response = await fetch(`${getAIServiceUrl()}/api/webhook/delete`, {
        method: "POST",
        headers: await buildWebhookHeaders(payload),
        body: payload,
      });

      if (!response.ok) {
        const errorText = await response.text();
        console.error(`Failed to delete from AI service: ${errorText}`);
        return { success: false, error: errorText };
      }

      const result = await response.json();
      console.log(`Deleted document ${args.documentId} from AI service:`, result);
      return { success: true, ...result };
    } catch (error) {
      // Log but don't throw - AI service might be down, but Convex deletion should still succeed
      console.error("Error deleting from AI service:", error);
      return {
        success: false,
        error: error instanceof Error ? error.message : "Unknown error",
      };
    }
  },
});

/**
 * Batch delete documents from AI service
 */
export const batchDeleteFromAIService = internalAction({
  args: {
    documentIds: v.array(v.string()),
  },
  handler: async (_ctx, args) => {
    try {
      const payload = JSON.stringify({
        document_ids: args.documentIds,
      });
      const response = await fetch(`${getAIServiceUrl()}/api/webhook/batch-delete`, {
        method: "POST",
        headers: await buildWebhookHeaders(payload),
        body: payload,
      });

      if (!response.ok) {
        const errorText = await response.text();
        console.error(`Failed to batch delete from AI service: ${errorText}`);
        return { success: false, error: errorText };
      }

      const result = await response.json();
      console.log(`Batch deleted ${args.documentIds.length} documents from AI service:`, result);
      return { success: true, ...result };
    } catch (error) {
      console.error("Error batch deleting from AI service:", error);
      return {
        success: false,
        error: error instanceof Error ? error.message : "Unknown error",
      };
    }
  },
});
