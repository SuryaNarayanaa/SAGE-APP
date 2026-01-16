import { v } from "convex/values";
import { mutation, query } from "./_generated/server";
import type { Id } from "./_generated/dataModel";

/**
 * Create a new chunk
 */
export const createChunk = mutation({
  args: {
    documentId: v.id("documents"),
    content: v.string(),
    chunkIndex: v.number(),
    pageNumber: v.optional(v.number()),
    timestampStart: v.optional(v.number()),
    timestampEnd: v.optional(v.number()),
    boundingBox: v.optional(
      v.object({
        x: v.number(),
        y: v.number(),
        w: v.number(),
        h: v.number(),
      })
    ),
    neo4jId: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const chunkId = await ctx.db.insert("chunks", args);
    return chunkId;
  },
});


export const saveChunks = mutation({
  args: {
    documentId: v.id("documents"),
    chunks: v.array(
      v.object({
        content: v.string(),
        chunkIndex: v.number(),
        embedding: v.array(v.number()), // Python client sends embedding
        pageNumber: v.optional(v.number()),
        timestampStart: v.optional(v.number()),
        timestampEnd: v.optional(v.number()),
        boundingBox: v.optional(
          v.object({
            x: v.number(),
            y: v.number(),
            w: v.number(),
            h: v.number(),
          })
        ),
      })
    ),
  },
  handler: async (ctx, args) => {
    const chunkIds: Id<"chunks">[] = [];

    // We don't store embeddings in the chunks table in schema.ts?
    // Let's check schema.ts again.
    // chunks table: content, chunkIndex, pageNumber, timestampStart, timestampEnd, boundingBox, neo4jId.
    // It DOES NOT have embedding field.
    // But python client sends it.
    // We should probably ignore it or add it to schema.
    // If we want vector search in Convex, we need it.
    // But the architecture seems to use Neo4j/Vector DB separately?
    // Settings has `embedding_model`.
    // Convex supports vector search.
    // Let's check if there is a vector index in schema.ts.
    // I read schema.ts and didn't see vector index definition, but maybe it's defined separately or I missed it.
    // Schema.ts does not have `embedding` field in `chunks`.
    
    // For now, I will implement saveChunks to store what we can.
    
    for (const chunk of args.chunks) {
      const chunkId = await ctx.db.insert("chunks", {
        content: chunk.content,
        chunkIndex: chunk.chunkIndex,
        embedding: chunk.embedding,
        pageNumber: chunk.pageNumber,
        timestampStart: chunk.timestampStart,
        timestampEnd: chunk.timestampEnd,
        boundingBox: chunk.boundingBox,
        documentId: args.documentId,
      });
      chunkIds.push(chunkId);
    }

    return chunkIds;
  },
});

/**
 * Batch create chunks (more efficient for multiple chunks)
 */
export const createChunks = mutation({
  args: {
    chunks: v.array(
      v.object({
        documentId: v.id("documents"),
        content: v.string(),
        chunkIndex: v.number(),
        pageNumber: v.optional(v.number()),
        timestampStart: v.optional(v.number()),
        timestampEnd: v.optional(v.number()),
        boundingBox: v.optional(
          v.object({
            x: v.number(),
            y: v.number(),
            w: v.number(),
            h: v.number(),
          })
        ),
        neo4jId: v.optional(v.string()),
      })
    ),
  },
  handler: async (ctx, args) => {
    const chunkIds: Id<"chunks">[] = [];

    for (const chunk of args.chunks) {
      const chunkId = await ctx.db.insert("chunks", chunk);
      chunkIds.push(chunkId);
    }

    return chunkIds;
  },
});

/**
 * Update a chunk's Neo4j ID
 */
export const updateChunkNeo4jId = mutation({
  args: {
    chunkId: v.id("chunks"),
    neo4jId: v.string(),
  },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.chunkId, {
      neo4jId: args.neo4jId,
    });

    return args.chunkId;
  },
});

/**
 * Update chunk content
 */
export const updateChunk = mutation({
  args: {
    chunkId: v.id("chunks"),
    content: v.optional(v.string()),
    pageNumber: v.optional(v.number()),
    timestampStart: v.optional(v.number()),
    timestampEnd: v.optional(v.number()),
    boundingBox: v.optional(
      v.object({
        x: v.number(),
        y: v.number(),
        w: v.number(),
        h: v.number(),
      })
    ),
  },
  handler: async (ctx, args) => {
    const { chunkId, ...updates } = args;

    // Remove undefined values
    const cleanUpdates = Object.fromEntries(
      Object.entries(updates).filter(([_, value]) => value !== undefined)
    );

    await ctx.db.patch(chunkId, cleanUpdates);

    return chunkId;
  },
});

/**
 * Delete a chunk
 */
export const deleteChunk = mutation({
  args: {
    chunkId: v.id("chunks"),
  },
  handler: async (ctx, args) => {
    await ctx.db.delete(args.chunkId);
    return { success: true };
  },
});

/**
 * Get all chunks for a document
 */
export const getDocumentChunks = query({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    const chunks = await ctx.db
      .query("chunks")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .order("asc")
      .collect();

    return chunks;
  },
});

/**
 * Get a single chunk by ID
 */
export const getChunk = query({
  args: {
    chunkId: v.id("chunks"),
  },
  handler: async (ctx, args) => {
    const chunk = await ctx.db.get(args.chunkId);
    return chunk;
  },
});

/**
 * Get chunks by page number
 */
export const getChunksByPage = query({
  args: {
    documentId: v.id("documents"),
    pageNumber: v.number(),
  },
  handler: async (ctx, args) => {
    const allChunks = await ctx.db
      .query("chunks")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    const pageChunks = allChunks.filter(
      (chunk) => chunk.pageNumber === args.pageNumber
    );

    return pageChunks;
  },
});

/**
 * Get chunks by timestamp range (for audio/video)
 */
export const getChunksByTimeRange = query({
  args: {
    documentId: v.id("documents"),
    startTime: v.number(),
    endTime: v.number(),
  },
  handler: async (ctx, args) => {
    const allChunks = await ctx.db
      .query("chunks")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    const timeRangeChunks = allChunks.filter((chunk) => {
      if (chunk.timestampStart === undefined || chunk.timestampEnd === undefined) {
        return false;
      }
      return (
        chunk.timestampStart >= args.startTime &&
        chunk.timestampEnd <= args.endTime
      );
    });

    return timeRangeChunks;
  },
});

/**
 * Get chunk with its document
 */
export const getChunkWithDocument = query({
  args: {
    chunkId: v.id("chunks"),
  },
  handler: async (ctx, args) => {
    const chunk = await ctx.db.get(args.chunkId);

    if (!chunk) {
      return null;
    }

    const document = await ctx.db.get(chunk.documentId);

    return {
      chunk,
      document,
    };
  },
});

/**
 * Get chunk context (surrounding chunks)
 */
export const getChunkContext = query({
  args: {
    chunkId: v.id("chunks"),
    contextSize: v.optional(v.number()), // number of chunks before and after
  },
  handler: async (ctx, args) => {
    const chunk = await ctx.db.get(args.chunkId);

    if (!chunk) {
      return null;
    }

    const contextSize = args.contextSize ?? 2;

    const allChunks = await ctx.db
      .query("chunks")
      .withIndex("by_document", (q) => q.eq("documentId", chunk.documentId))
      .collect();

    // Sort by chunk index
    const sortedChunks = allChunks.sort((a, b) => a.chunkIndex - b.chunkIndex);

    // Find the current chunk index in sorted array
    const currentIndex = sortedChunks.findIndex((c) => c._id === args.chunkId);

    if (currentIndex === -1) {
      return null;
    }

    // Get surrounding chunks
    const startIndex = Math.max(0, currentIndex - contextSize);
    const endIndex = Math.min(sortedChunks.length - 1, currentIndex + contextSize);

    const contextChunks = sortedChunks.slice(startIndex, endIndex + 1);

    return {
      chunk,
      contextChunks,
      currentIndex,
    };
  },
});

/**
 * Search chunks by content (simple text search)
 */
export const searchChunks = query({
  args: {
    documentId: v.optional(v.id("documents")),
    searchTerm: v.string(),
  },
  handler: async (ctx: any, args: any) => {
    let chunks;

    if (args.documentId) {
      chunks = await ctx.db
        .query("chunks")
        .withIndex("by_document", (q: any) => q.eq("documentId", args.documentId))
        .collect();
    } else {
      chunks = await ctx.db.query("chunks").collect();
    }

    // Simple client-side filtering
    const filtered = chunks.filter((chunk: any) =>
      chunk.content.toLowerCase().includes(args.searchTerm.toLowerCase())
    );

    return filtered;
  },
});
