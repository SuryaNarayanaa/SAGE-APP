import { v } from "convex/values";
import { mutation, query } from "./_generated/server";
import type { Id } from "./_generated/dataModel";

/**
 * Create a new entity
 */
export const createEntity = mutation({
  args: {
    name: v.string(),
    entityType: v.string(),
    documentId: v.id("documents"),
    chunkIds: v.array(v.id("chunks")),
    metadata: v.optional(
      v.object({
        description: v.optional(v.string()),
        confidence: v.optional(v.number()),
        aliases: v.optional(v.array(v.string())),
      })
    ),
    neo4jId: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const entityId = await ctx.db.insert("entities", args);
    return entityId;
  },
});


export const saveEntities = mutation({
  args: {
    documentId: v.id("documents"),
    entities: v.array(v.any()), // Use v.any() to be flexible or define stricter schema
  },
  handler: async (ctx, args) => {
    // Wrapper for createEntities but adapting if needed
    // Python client sends list of dicts.
    // The createEntities expects specific shape.
    // Let's assume Python client matches.
    
    const entityIds = [];
    for (const entity of args.entities) {
      // Need to ensure format matches
      // entity from python: {name, type, ...}
      // schema: name, entityType
      
      const entityData = {
        name: entity.name,
        entityType: entity.type || entity.entityType || "UNKNOWN",
        documentId: args.documentId,
        chunkIds: entity.chunkIds || [], // Need chunk IDs
        metadata: entity.metadata,
      };
       
      // This might be tricky if Python client doesn't send chunkIds
      // Python code says: save_entities(doc_id, entities)
      // Entities extraction usually gives text and type.
      // Linking to chunks happens if we know which chunk it came from.
      
      const entityId = await ctx.db.insert("entities", entityData);
      entityIds.push(entityId);
    }
    return entityIds;
  }
});

/**
 * Batch create entities
 */
export const createEntities = mutation({
  args: {
    entities: v.array(
      v.object({
        name: v.string(),
        entityType: v.string(),
        documentId: v.id("documents"),
        chunkIds: v.array(v.id("chunks")),
        metadata: v.optional(
          v.object({
            description: v.optional(v.string()),
            confidence: v.optional(v.number()),
            aliases: v.optional(v.array(v.string())),
          })
        ),
        neo4jId: v.optional(v.string()),
      })
    ),
  },
  handler: async (ctx, args) => {
    const entityIds: Id<"entities">[] = [];

    for (const entity of args.entities) {
      const entityId = await ctx.db.insert("entities", entity);
      entityIds.push(entityId);
    }

    return entityIds;
  },
});

/**
 * Update an entity
 */
export const updateEntity = mutation({
  args: {
    entityId: v.id("entities"),
    name: v.optional(v.string()),
    entityType: v.optional(v.string()),
    chunkIds: v.optional(v.array(v.id("chunks"))),
    metadata: v.optional(
      v.object({
        description: v.optional(v.string()),
        confidence: v.optional(v.number()),
        aliases: v.optional(v.array(v.string())),
      })
    ),
    neo4jId: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const { entityId, ...updates } = args;

    // Remove undefined values
    const cleanUpdates = Object.fromEntries(
      Object.entries(updates).filter(([_, value]) => value !== undefined)
    );

    await ctx.db.patch(entityId, cleanUpdates);

    return entityId;
  },
});

/**
 * Add chunk references to an entity
 */
export const addChunksToEntity = mutation({
  args: {
    entityId: v.id("entities"),
    chunkIds: v.array(v.id("chunks")),
  },
  handler: async (ctx, args) => {
    const entity = await ctx.db.get(args.entityId);

    if (!entity) {
      throw new Error("Entity not found");
    }

    // Combine existing chunk IDs with new ones, avoiding duplicates
    const uniqueChunkIds = Array.from(
      new Set([...entity.chunkIds, ...args.chunkIds])
    );

    await ctx.db.patch(args.entityId, {
      chunkIds: uniqueChunkIds,
    });

    return args.entityId;
  },
});

/**
 * Delete an entity
 */
export const deleteEntity = mutation({
  args: {
    entityId: v.id("entities"),
  },
  handler: async (ctx, args) => {
    await ctx.db.delete(args.entityId);
    return { success: true };
  },
});

/**
 * Get all entities for a document
 */
export const getDocumentEntities = query({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    const entities = await ctx.db
      .query("entities")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    return entities;
  },
});

/**
 * Get entities by type
 */
export const getEntitiesByType = query({
  args: {
    entityType: v.string(),
    documentId: v.optional(v.id("documents")),
  },
  handler: async (ctx, args) => {
    let entities;

    if (args.documentId) {
      const allEntities = await ctx.db
        .query("entities")
        .withIndex("by_document", (q: any) => q.eq("documentId", args.documentId))
        .collect();

      entities = allEntities.filter((e: any) => e.entityType === args.entityType);
    } else {
      entities = await ctx.db
        .query("entities")
        .withIndex("by_type", (q: any) => q.eq("entityType", args.entityType))
        .collect();
    }

    return entities;
  },
});

/**
 * Get a single entity by ID
 */
export const getEntity = query({
  args: {
    entityId: v.id("entities"),
  },
  handler: async (ctx, args) => {
    const entity = await ctx.db.get(args.entityId);
    return entity;
  },
});

/**
 * Get entity with its chunks
 */
export const getEntityWithChunks = query({
  args: {
    entityId: v.id("entities"),
  },
  handler: async (ctx, args) => {
    const entity = await ctx.db.get(args.entityId);

    if (!entity) {
      return null;
    }

    const chunks = await Promise.all(
      entity.chunkIds.map((chunkId) => ctx.db.get(chunkId))
    );

    // Filter out any null values (in case some chunks were deleted)
    const validChunks = chunks.filter((chunk) => chunk !== null);

    return {
      ...entity,
      chunks: validChunks,
    };
  },
});

/**
 * Search entities by name
 */
export const searchEntities = query({
  args: {
    searchTerm: v.string(),
    entityType: v.optional(v.string()),
    documentId: v.optional(v.id("documents")),
  },
  handler: async (ctx: any, args: any) => {
    let entities;

    if (args.documentId) {
      entities = await ctx.db
        .query("entities")
        .withIndex("by_document", (q: any) => q.eq("documentId", args.documentId))
        .collect();
    } else {
      entities = await ctx.db.query("entities").collect();
    }

    // Filter by type if specified
    if (args.entityType) {
      entities = entities.filter((e: any) => e.entityType === args.entityType);
    }

    // Filter by search term
    const filtered = entities.filter((entity: any) =>
      entity.name.toLowerCase().includes(args.searchTerm.toLowerCase())
    );

    return filtered;
  },
});

/**
 * Get entity types for a document
 */
export const getDocumentEntityTypes = query({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    const entities = await ctx.db
      .query("entities")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    // Get unique entity types
    const types = Array.from(new Set(entities.map((e) => e.entityType)));

    // Count entities per type
    const typeCounts = types.map((type) => ({
      type,
      count: entities.filter((e) => e.entityType === type).length,
    }));

    return typeCounts;
  },
});

/**
 * Get related entities (entities that share chunks)
 */
export const getRelatedEntities = query({
  args: {
    entityId: v.id("entities"),
  },
  handler: async (ctx, args) => {
    const entity = await ctx.db.get(args.entityId);

    if (!entity) {
      return null;
    }

    // Get all entities from the same document
    const allEntities = await ctx.db
      .query("entities")
      .withIndex("by_document", (q) => q.eq("documentId", entity.documentId))
      .collect();

    // Find entities that share chunks
    const relatedEntities = allEntities.filter((e) => {
      if (e._id === args.entityId) {
        return false; // Exclude the entity itself
      }

      // Check if there's any chunk overlap
      const hasOverlap = e.chunkIds.some((chunkId) =>
        entity.chunkIds.includes(chunkId)
      );

      return hasOverlap;
    });

    return relatedEntities;
  },
});

/**
 * Get entities for a specific chunk
 */
export const getChunkEntities = query({
  args: {
    chunkId: v.id("chunks"),
  },
  handler: async (ctx, args) => {
    const chunk = await ctx.db.get(args.chunkId);

    if (!chunk) {
      return [];
    }

    const entities = await ctx.db
      .query("entities")
      .withIndex("by_document", (q) => q.eq("documentId", chunk.documentId))
      .collect();

    // Filter entities that reference this chunk
    const chunkEntities = entities.filter((e) =>
      e.chunkIds.includes(args.chunkId)
    );

    return chunkEntities;
  },
});
