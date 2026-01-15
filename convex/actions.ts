import { v } from "convex/values";
import { action, internalAction } from "./_generated/server";
import { internal } from "./_generated/api";
import { Id } from "./_generated/dataModel";

// Configuration for Python AI service
const AI_SERVICE_URL = process.env.AI_SERVICE_URL || "http://localhost:8000";

/**
 * Trigger document processing in Python AI service
 */
export const triggerDocumentProcessing = action({
  args: {
    documentId: v.id("documents"),
    processingType: v.optional(v.string()), // "full", "parsing", "embedding", "entities"
  },
  handler: async (ctx, args) => {
    try {
      // Get document details
      const document = await ctx.runQuery(internal.documents.getDocument, {
        documentId: args.documentId,
      });

      if (!document) {
        throw new Error("Document not found");
      }

      if (!document.storageId) {
        throw new Error("Document has no storage ID");
      }

      // Get file URL from storage
      const fileUrl = await ctx.storage.getUrl(document.storageId);

      if (!fileUrl) {
        throw new Error("Could not get file URL");
      }

      // Create processing job
      const jobId = await ctx.runMutation(internal.jobs.createJob, {
        documentId: args.documentId,
        jobType: args.processingType || "full",
        progress: 0,
      });

      // Call Python AI service
      const response = await fetch(`${AI_SERVICE_URL}/api/process`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          documentId: args.documentId,
          jobId,
          fileUrl,
          filename: document.filename,
          fileType: document.fileType,
          processingType: args.processingType || "full",
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`AI service error: ${errorText}`);
      }

      const result = await response.json();

      // Update job status
      await ctx.runMutation(internal.jobs.updateJobStatus, {
        jobId,
        status: "running",
        progress: 10,
      });

      return {
        success: true,
        jobId,
        message: "Processing started",
      };
    } catch (error) {
      console.error("Error triggering document processing:", error);
      
      // Update document status to failed
      await ctx.runMutation(internal.documents.updateDocumentStatus, {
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
  },
  handler: async (ctx, args) => {
    try {
      // Create query record
      const queryId = await ctx.runMutation(internal.queries.createQuery, {
        userId: args.userId,
        question: args.question,
      });

      // Call Python AI service for answer generation
      const response = await fetch(`${AI_SERVICE_URL}/api/query`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          queryId,
          question: args.question,
          documentIds: args.documentIds,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`AI service error: ${errorText}`);
      }

      const result = await response.json();

      // Update query with answer and citations
      await ctx.runMutation(internal.queries.updateQuery, {
        queryId,
        answer: result.answer,
        status: "completed",
      });

      // Store citations
      if (result.citations && result.citations.length > 0) {
        await ctx.runMutation(internal.citations.createCitations, {
          citations: result.citations.map((citation: any) => ({
            ...citation,
            queryId,
          })),
        });
      }

      return {
        queryId,
        answer: result.answer,
        citations: result.citations,
      };
    } catch (error) {
      console.error("Error querying AI:", error);
      throw error;
    }
  },
});

/**
 * Extract entities from a document using AI
 */
export const extractEntities = internalAction({
  args: {
    documentId: v.id("documents"),
    chunkIds: v.optional(v.array(v.id("chunks"))),
  },
  handler: async (ctx, args) => {
    try {
      // Get document and chunks
      const document = await ctx.runQuery(internal.documents.getDocument, {
        documentId: args.documentId,
      });

      if (!document) {
        throw new Error("Document not found");
      }

      let chunks;
      if (args.chunkIds) {
        chunks = await Promise.all(
          args.chunkIds.map((chunkId) =>
            ctx.runQuery(internal.chunks.getChunk, { chunkId })
          )
        );
      } else {
        chunks = await ctx.runQuery(internal.chunks.getDocumentChunks, {
          documentId: args.documentId,
        });
      }

      // Call Python AI service for entity extraction
      const response = await fetch(`${AI_SERVICE_URL}/api/extract-entities`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          documentId: args.documentId,
          chunks: chunks.map((chunk: any) => ({
            id: chunk?._id,
            content: chunk?.content,
          })),
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`AI service error: ${errorText}`);
      }

      const result = await response.json();

      // Store extracted entities
      if (result.entities && result.entities.length > 0) {
        await ctx.runMutation(internal.entities.createEntities, {
          entities: result.entities,
        });
      }

      return {
        success: true,
        entityCount: result.entities.length,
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
      const jobId = await ctx.runMutation(internal.jobs.createJob, {
        documentId: args.documentId,
        jobType: "graph_building",
        progress: 0,
      });

      // Call Python AI service to build knowledge graph
      const response = await fetch(`${AI_SERVICE_URL}/api/build-graph`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          documentId: args.documentId,
          jobId,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`AI service error: ${errorText}`);
      }

      const result = await response.json();

      await ctx.runMutation(internal.jobs.completeJob, {
        jobId,
        result,
      });

      return {
        success: true,
        nodeCount: result.nodeCount,
        relationshipCount: result.relationshipCount,
      };
    } catch (error) {
      console.error("Error building knowledge graph:", error);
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
      const response = await fetch(`${AI_SERVICE_URL}/health`, {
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
