/**
 * SAGE AI Agent - Intelligent Knowledge Graph Assistant
 * Uses Convex Agent component for persistent chat with tool calling
 */

import { Agent, createTool } from "@convex-dev/agent";
import { openai } from "@ai-sdk/openai";
import { components, internal, api } from "./_generated/api";
import { action, internalAction } from "./_generated/server";
import { v } from "convex/values";

// ============================================================================
// SAGE AGENT DEFINITION
// ============================================================================

/**
 * The primary SAGE agent for knowledge graph queries
 * Supports multi-turn conversations with document context
 */
export const sageAgent = new Agent(components.agent, {
  name: "SAGE Assistant",
  languageModel: openai.chat("gpt-4o-mini"),
  textEmbeddingModel: openai.embedding("text-embedding-3-small"),
  instructions: `You are SAGE (Strategic AI for Goal-Driven Enterprises), an intelligent knowledge graph assistant.

Your capabilities:
1. Answer questions based on uploaded documents and the knowledge graph
2. Search through document chunks using semantic search
3. Find entities and relationships in the knowledge base
4. Provide citations for all factual claims
5. Perform web searches when needed for current information

Guidelines:
- Always cite your sources when referencing document content
- Be concise but thorough in your responses
- If you don't have enough information, say so clearly
- Use the available tools to search the knowledge base before answering
- Format responses with clear structure when appropriate

You have access to the user's uploaded documents and can search through them to find relevant information.`,
  tools: {
    searchDocuments,
    searchEntities,
    getDocumentInfo,
    webSearch,
  },
  // Enable context window management for long conversations
  contextOptions: {
    // Include recent messages in context
    recentMessages: 20,
    // Use vector search for older relevant messages
    searchOptions: {
      maxResults: 5,
      textSearch: true,
    },
  },
});

/**
 * Research agent for deep document analysis
 */
export const researchAgent = new Agent(components.agent, {
  name: "Research Analyst",
  languageModel: openai.chat("gpt-4o"),
  textEmbeddingModel: openai.embedding("text-embedding-3-small"),
  instructions: `You are a research analyst specializing in deep document analysis.

Your role:
1. Perform thorough analysis of documents
2. Identify key themes, entities, and relationships
3. Generate comprehensive summaries
4. Find connections between different documents
5. Provide detailed citations and evidence

Be thorough, analytical, and precise in your responses.`,
  tools: {
    searchDocuments,
    searchEntities,
    getDocumentInfo,
    analyzeDocument,
  },
});

// ============================================================================
// AGENT TOOLS
// ============================================================================

/**
 * Tool: Search documents using semantic search
 */
const searchDocuments = createTool({
  name: "searchDocuments",
  description: "Search through document chunks using semantic similarity. Use this to find relevant content from uploaded documents.",
  args: {
    query: v.string(),
    topK: v.optional(v.number()),
    documentIds: v.optional(v.array(v.string())),
  },
  handler: async (ctx, args) => {
    try {
      const response = await fetch("http://localhost:8000/query/search", {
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
        return { error: "Search failed", results: [] };
      }

      const data = await response.json();
      return {
        results: data.results?.map((r: any) => ({
          content: r.content,
          documentId: r.document_id,
          score: r.score,
          pageNumber: r.page_number,
        })) ?? [],
        totalResults: data.results?.length ?? 0,
      };
    } catch (error) {
      return { error: "Search service unavailable", results: [] };
    }
  },
});

/**
 * Tool: Search entities in the knowledge graph
 */
const searchEntities = createTool({
  name: "searchEntities",
  description: "Search for entities (people, organizations, concepts) in the knowledge graph.",
  args: {
    query: v.string(),
    entityTypes: v.optional(v.array(v.string())),
    maxResults: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    try {
      const params = new URLSearchParams({ 
        query: args.query, 
        max_nodes: (args.maxResults ?? 20).toString() 
      });
      
      if (args.entityTypes) {
        args.entityTypes.forEach(t => params.append('entity_types', t));
      }

      const response = await fetch(`http://localhost:8000/graph/search?${params}`);

      if (!response.ok) {
        return { error: "Entity search failed", entities: [] };
      }

      const data = await response.json();
      return {
        entities: data.nodes?.map((n: any) => ({
          name: n.label,
          type: n.type,
          metadata: n.metadata,
        })) ?? [],
        relationships: data.links?.length ?? 0,
      };
    } catch (error) {
      return { error: "Graph service unavailable", entities: [] };
    }
  },
});

/**
 * Tool: Get document information
 */
const getDocumentInfo = createTool({
  name: "getDocumentInfo",
  description: "Get detailed information about a specific document including metadata and statistics.",
  args: {
    documentId: v.string(),
  },
  handler: async (ctx, args) => {
    try {
      const response = await fetch(`http://localhost:8000/ingest/status/${args.documentId}`);

      if (!response.ok) {
        return { error: "Document not found" };
      }

      const data = await response.json();
      return {
        filename: data.filename,
        fileType: data.file_type,
        status: data.status,
        chunkCount: data.chunk_count,
        entityCount: data.entity_count,
        uploadedAt: data.uploaded_at,
      };
    } catch (error) {
      return { error: "Could not fetch document info" };
    }
  },
});

/**
 * Tool: Perform web search for current information
 */
const webSearch = createTool({
  name: "webSearch",
  description: "Search the web for current information. Use this when the knowledge base doesn't have the answer or for recent events.",
  args: {
    query: v.string(),
    maxResults: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    try {
      const response = await fetch("http://localhost:8000/query/web-search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: args.query,
          max_results: args.maxResults ?? 5,
        }),
      });

      if (!response.ok) {
        return { error: "Web search unavailable", results: [] };
      }

      const data = await response.json();
      return {
        results: data.results ?? [],
        source: "web",
      };
    } catch (error) {
      return { error: "Web search failed", results: [] };
    }
  },
});

/**
 * Tool: Analyze document in depth
 */
const analyzeDocument = createTool({
  name: "analyzeDocument",
  description: "Perform deep analysis on a document including entity extraction and theme identification.",
  args: {
    documentId: v.string(),
    analysisType: v.optional(v.string()), // "summary", "entities", "themes", "full"
  },
  handler: async (ctx, args) => {
    try {
      // Get document chunks
      const chunksResponse = await fetch(
        `http://localhost:8000/ingest/document/${args.documentId}/chunks`
      );

      if (!chunksResponse.ok) {
        return { error: "Could not fetch document content" };
      }

      const chunks = await chunksResponse.json();

      // Get entities
      const entitiesResponse = await fetch(
        `http://localhost:8000/graph/document/${args.documentId}?include_entities=true`
      );

      const graphData = entitiesResponse.ok ? await entitiesResponse.json() : { nodes: [] };

      return {
        chunkCount: chunks.length,
        totalCharacters: chunks.reduce((sum: number, c: any) => sum + (c.content?.length ?? 0), 0),
        entities: graphData.nodes?.filter((n: any) => n.type !== 'Chunk') ?? [],
        sampleContent: chunks.slice(0, 3).map((c: any) => c.content?.substring(0, 200)),
      };
    } catch (error) {
      return { error: "Analysis failed" };
    }
  },
});

// ============================================================================
// AGENT ACTIONS
// ============================================================================

/**
 * Start a new conversation thread with SAGE
 */
export const startThread = action({
  args: {
    userId: v.string(),
    initialMessage: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const { threadId, thread } = await sageAgent.createThread(ctx, {
      userId: args.userId,
    });

    let response = null;
    if (args.initialMessage) {
      const result = await thread.generateText({
        prompt: args.initialMessage,
      });
      response = result.text;
    }

    return {
      threadId,
      response,
    };
  },
});

/**
 * Continue an existing conversation
 */
export const chat = action({
  args: {
    threadId: v.string(),
    message: v.string(),
  },
  handler: async (ctx, args) => {
    const { thread } = await sageAgent.continueThread(ctx, {
      threadId: args.threadId,
    });

    const result = await thread.generateText({
      prompt: args.message,
    });

    return {
      response: result.text,
      toolCalls: result.toolCalls?.map((tc: any) => ({
        name: tc.toolName,
        args: tc.args,
      })),
    };
  },
});

/**
 * Stream a chat response
 */
export const chatStream = action({
  args: {
    threadId: v.string(),
    message: v.string(),
  },
  handler: async (ctx, args) => {
    const { thread } = await sageAgent.continueThread(ctx, {
      threadId: args.threadId,
    });

    // Start streaming - the client will read from the thread messages
    const result = await thread.generateText({
      prompt: args.message,
    });

    return {
      messageId: result.messageId,
      text: result.text,
    };
  },
});

/**
 * Get thread messages with pagination
 */
export const getThreadMessages = action({
  args: {
    threadId: v.string(),
    limit: v.optional(v.number()),
    cursor: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const messages = await sageAgent.listMessages(ctx, {
      threadId: args.threadId,
      limit: args.limit ?? 50,
      order: "desc",
    });

    return {
      messages: messages.map((m: any) => ({
        id: m._id,
        role: m.role,
        content: m.content,
        createdAt: m._creationTime,
        toolCalls: m.toolCalls,
      })),
    };
  },
});

/**
 * Research query with deep analysis
 */
export const researchQuery = action({
  args: {
    userId: v.string(),
    question: v.string(),
    documentIds: v.optional(v.array(v.string())),
  },
  handler: async (ctx, args) => {
    const { thread } = await researchAgent.createThread(ctx, {
      userId: args.userId,
    });

    const prompt = args.documentIds?.length
      ? `Analyze the following documents (IDs: ${args.documentIds.join(", ")}) and answer: ${args.question}`
      : args.question;

    const result = await thread.generateText({
      prompt,
    });

    return {
      analysis: result.text,
      toolsUsed: result.toolCalls?.map((tc: any) => tc.toolName) ?? [],
    };
  },
});

/**
 * Generate structured output (e.g., summaries, reports)
 */
export const generateStructuredOutput = action({
  args: {
    threadId: v.optional(v.string()),
    prompt: v.string(),
    outputType: v.string(), // "summary", "report", "analysis", "comparison"
  },
  handler: async (ctx, args) => {
    const agent = args.outputType === "analysis" ? researchAgent : sageAgent;

    let thread;
    if (args.threadId) {
      const result = await agent.continueThread(ctx, { threadId: args.threadId });
      thread = result.thread;
    } else {
      const result = await agent.createThread(ctx, {});
      thread = result.thread;
    }

    const structuredPrompt = `Generate a ${args.outputType} for: ${args.prompt}
    
Format your response with clear sections and bullet points where appropriate.`;

    const result = await thread.generateText({
      prompt: structuredPrompt,
    });

    return {
      output: result.text,
      outputType: args.outputType,
    };
  },
});
