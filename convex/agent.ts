/**
 * SAGE AI Agent - Intelligent Knowledge Graph Assistant
 * 
 * NOTE: This file is a placeholder for Convex Agent integration.
 * The full agent functionality requires:
 * 1. Running `npx convex dev` to generate types
 * 2. Setting OPENAI_API_KEY in Convex environment
 * 3. Proper component registration in convex.config.ts
 * 
 * Currently, the frontend falls back to direct API calls.
 */

import { action } from "./_generated/server";
import { v } from "convex/values";
import { getAIServiceUrl } from "./config";

// ============================================================================
// AGENT ACTIONS - Direct API Fallback
// ============================================================================

/**
 * Query the AI service directly
 * This is a fallback until full agent integration is complete
 */
export const query = action({
  args: {
    question: v.string(),
    documentIds: v.optional(v.array(v.string())),
    useWebSearch: v.optional(v.boolean()),
    maxContexts: v.optional(v.number()),
    strictGrounding: v.optional(v.boolean()),
  },
  handler: async (_ctx, args) => {
    try {
      const response = await fetch(`${getAIServiceUrl()}/query/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: args.question,
          document_ids: args.documentIds,
          use_web_search: args.useWebSearch ?? true,
          strict_grounding: args.strictGrounding ?? false,
          max_contexts: args.maxContexts ?? 10,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        return { 
          success: false, 
          error: errorText,
          answer: null,
          citations: [],
        };
      }

      const result = await response.json();
      return {
        success: true,
        answer: result.answer,
        citations: result.citations ?? [],
        metadata: {
          ...(result.metadata ?? {}),
          answerMode: result.answer_mode,
          grounded: result.grounded,
        },
      };
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : "Query failed",
        answer: null,
        citations: [],
      };
    }
  },
});

/**
 * Search documents using semantic search
 */
export const searchDocuments = action({
  args: {
    query: v.string(),
    topK: v.optional(v.number()),
    documentIds: v.optional(v.array(v.string())),
  },
  handler: async (_ctx, args) => {
    try {
      const response = await fetch(`${getAIServiceUrl()}/query/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: args.query,
          search_type: "hybrid",
          top_k: args.topK ?? 10,
          document_ids: args.documentIds,
        }),
      });

      if (!response.ok) {
        return { success: false, error: "Search failed", results: [] };
      }

      const data = await response.json();
      return {
        success: true,
        results: data.results?.map((r: Record<string, unknown>) => ({
          content: r.content,
          documentId: r.document_id,
          score: r.score,
          pageNumber: r.page_number,
        })) ?? [],
        totalResults: data.results?.length ?? 0,
      };
    } catch (error) {
      return { 
        success: false, 
        error: "Search service unavailable", 
        results: [] 
      };
    }
  },
});

/**
 * Search entities in the knowledge graph
 */
export const searchEntities = action({
  args: {
    query: v.string(),
    entityTypes: v.optional(v.array(v.string())),
    maxResults: v.optional(v.number()),
  },
  handler: async (_ctx, args) => {
    try {
      const params = new URLSearchParams({ 
        query: args.query, 
        max_nodes: (args.maxResults ?? 20).toString() 
      });
      
      if (args.entityTypes) {
        args.entityTypes.forEach(t => params.append("entity_types", t));
      }

      const response = await fetch(`${getAIServiceUrl()}/graph/search?${params}`);

      if (!response.ok) {
        return { success: false, error: "Entity search failed", entities: [] };
      }

      const data = await response.json();
      return {
        success: true,
        entities: data.nodes?.map((n: Record<string, unknown>) => ({
          name: n.label,
          type: n.type,
          metadata: n.metadata,
        })) ?? [],
        relationships: data.links?.length ?? 0,
      };
    } catch (error) {
      return { 
        success: false, 
        error: "Graph service unavailable", 
        entities: [] 
      };
    }
  },
});

/**
 * Get document information
 */
export const getDocumentInfo = action({
  args: {
    documentId: v.string(),
  },
  handler: async (_ctx, args) => {
    try {
      const response = await fetch(`${getAIServiceUrl()}/api/status/${args.documentId}`);

      if (!response.ok) {
        return { success: false, error: "Document not found" };
      }

      const data = await response.json();
      return {
        success: true,
        filename: data.filename,
        fileType: data.file_type,
        status: data.status,
        chunkCount: data.chunk_count,
        entityCount: data.entity_count,
        uploadedAt: data.uploaded_at,
      };
    } catch (error) {
      return { success: false, error: "Could not fetch document info" };
    }
  },
});

/**
 * Perform web search for current information
 */
export const webSearch = action({
  args: {
    query: v.string(),
    maxResults: v.optional(v.number()),
  },
  handler: async (_ctx, args) => {
    try {
      const response = await fetch(`${getAIServiceUrl()}/query/web-search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: args.query,
          max_results: args.maxResults ?? 5,
        }),
      });

      if (!response.ok) {
        return { success: false, error: "Web search unavailable", results: [] };
      }

      const data = await response.json();
      return {
        success: true,
        results: data.results ?? [],
        source: "web",
      };
    } catch (error) {
      return { success: false, error: "Web search failed", results: [] };
    }
  },
});

/**
 * Analyze a document in depth
 */
export const analyzeDocument = action({
  args: {
    documentId: v.string(),
    analysisType: v.optional(v.string()),
  },
  handler: async (_ctx, args) => {
    try {
      // Get document chunks
      const chunksResponse = await fetch(
        `${getAIServiceUrl()}/api/document/${args.documentId}/chunks`
      );

      if (!chunksResponse.ok) {
        return { success: false, error: "Could not fetch document content" };
      }

      const chunks = await chunksResponse.json();

      // Get entities
      const entitiesResponse = await fetch(
        `${getAIServiceUrl()}/graph/document/${args.documentId}?include_entities=true`
      );

      const graphData = entitiesResponse.ok 
        ? await entitiesResponse.json() 
        : { nodes: [] };

      return {
        success: true,
        chunkCount: chunks.length,
        totalCharacters: chunks.reduce(
          (sum: number, c: Record<string, unknown>) => 
            sum + ((c.content as string)?.length ?? 0), 
          0
        ),
        entities: graphData.nodes?.filter(
          (n: Record<string, unknown>) => n.type !== "Chunk"
        ) ?? [],
        sampleContent: chunks.slice(0, 3).map(
          (c: Record<string, unknown>) => 
            (c.content as string)?.substring(0, 200)
        ),
      };
    } catch (error) {
      return { success: false, error: "Analysis failed" };
    }
  },
});

// ============================================================================
// FUTURE: Full Agent Integration
// ============================================================================
// 
// When @convex-dev/agent is properly configured, the following would be used:
//
// import { Agent, createTool } from "@convex-dev/agent";
// import { openai } from "@ai-sdk/openai";
// import { components } from "./_generated/api";
//
// const searchDocumentsTool = createTool({ ... });
// 
// export const sageAgent = new Agent(components.agent, {
//   name: "SAGE Assistant",
//   languageModel: openai.chat("gpt-4o-mini"),
//   textEmbeddingModel: openai.embedding("text-embedding-3-small"),
//   instructions: "...",
//   tools: { searchDocuments: searchDocumentsTool },
// });
