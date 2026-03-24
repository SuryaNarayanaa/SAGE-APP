import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";
import { authTables } from "@convex-dev/auth/server";

export default defineSchema({
  // ============================================================================
  // CONVEX AUTH TABLES
  // ============================================================================
  ...authTables,

  // ============================================================================
  // USER MANAGEMENT & AUTHENTICATION (Extended user fields)
  // ============================================================================

  // Extended users table - adds SAGE-specific fields to auth users
  // The authTables already provides: users, accounts, sessions, verificationTokens
  // We extend users with additional fields using the same table
  users: defineTable({
    // Fields managed by Convex Auth
    email: v.optional(v.string()),
    name: v.optional(v.string()),
    image: v.optional(v.string()),
    emailVerificationTime: v.optional(v.number()),
    phone: v.optional(v.string()),
    phoneVerificationTime: v.optional(v.number()),
    isAnonymous: v.optional(v.boolean()),
    // SAGE-specific fields
    avatarUrl: v.optional(v.string()),
    role: v.optional(v.union(v.literal("user"), v.literal("admin"), v.literal("owner"))),
    workspaceId: v.optional(v.id("workspaces")),
    createdAt: v.optional(v.number()),
    lastLoginAt: v.optional(v.number()),
    isActive: v.optional(v.boolean()),
    // Stripe integration fields
    stripeCustomerId: v.optional(v.string()),
    metadata: v.optional(
      v.object({
        bio: v.optional(v.string()),
        company: v.optional(v.string()),
        location: v.optional(v.string()),
      })
    ),
  })
    .index("email", ["email"])
    .index("by_workspace", ["workspaceId"])
    .index("by_role", ["role"]),

  // Workspaces table - multi-tenant support
  workspaces: defineTable({
    name: v.string(),
    slug: v.string(), // URL-friendly identifier
    ownerId: v.id("users"),
    plan: v.union(
      v.literal("free"),
      v.literal("pro"),
      v.literal("enterprise")
    ),
    createdAt: v.number(),
    // Stripe subscription fields
    stripeSubscriptionId: v.optional(v.string()),
    stripePriceId: v.optional(v.string()),
    subscriptionCurrentPeriodEnd: v.optional(v.number()),
    settings: v.optional(
      v.object({
        allowPublicSharing: v.optional(v.boolean()),
        defaultRetentionDays: v.optional(v.number()),
        maxUploadSizeMB: v.optional(v.number()),
      })
    ),
  })
    .index("by_slug", ["slug"])
    .index("by_owner", ["ownerId"]),

  // API Keys table - for external API access
  apiKeys: defineTable({
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    name: v.string(),
    keyHash: v.string(), // Hashed API key
    keyPrefix: v.string(), // First 8 chars for identification
    scopes: v.array(v.string()), // ["read:documents", "write:documents", etc.]
    expiresAt: v.optional(v.number()),
    lastUsedAt: v.optional(v.number()),
    createdAt: v.number(),
    isActive: v.boolean(),
  })
    .index("by_user", ["userId"])
    .index("by_workspace", ["workspaceId"])
    .index("by_key_prefix", ["keyPrefix"]),

  // User LLM Preferences - stores user's own API keys and model preferences
  userLLMPreferences: defineTable({
    userId: v.id("users"),
    // OpenRouter configuration (encrypted API key stored securely)
    openrouterApiKey: v.optional(v.string()), // Encrypted API key
    openrouterModel: v.optional(v.string()), // Selected model ID
    // Provider preference order
    preferredProvider: v.optional(v.union(
      v.literal("openrouter"),
      v.literal("gemini"),
      v.literal("ollama"),
      v.literal("default")
    )),
    // Generation settings
    temperature: v.optional(v.number()),
    maxTokens: v.optional(v.number()),
    // Metadata
    createdAt: v.number(),
    updatedAt: v.number(),
  })
    .index("by_user", ["userId"]),

  // ============================================================================
  // USAGE TRACKING & ANALYTICS
  // ============================================================================

  // Usage tracking table
  usage: defineTable({
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    resourceType: v.string(), // "document", "query", "storage", "api_call"
    action: v.string(), // "upload", "process", "query", etc.
    quantity: v.number(), // bytes, count, etc.
    metadata: v.optional(v.any()),
    timestamp: v.number(),
    billingPeriod: v.string(), // "2024-01" format for monthly aggregation
  })
    .index("by_user", ["userId"])
    .index("by_workspace", ["workspaceId"])
    .index("by_billing_period", ["billingPeriod"])
    .index("by_user_and_period", ["userId", "billingPeriod"])
    .index("by_workspace_and_period", ["workspaceId", "billingPeriod"]),

  // Quotas table - rate limiting and usage limits
  quotas: defineTable({
    userId: v.optional(v.id("users")),
    workspaceId: v.optional(v.id("workspaces")),
    resourceType: v.string(), // "documents", "queries", "storage", "api_calls"
    limit: v.number(),
    used: v.number(),
    period: v.string(), // "daily", "monthly", "total"
    resetAt: v.optional(v.number()),
    createdAt: v.number(),
    updatedAt: v.number(),
  })
    .index("by_user", ["userId"])
    .index("by_workspace", ["workspaceId"])
    .index("by_user_and_resource", ["userId", "resourceType"])
    .index("by_workspace_and_resource", ["workspaceId", "resourceType"]),

  // ============================================================================
  // CORE DATA MODELS
  // ============================================================================

  // Documents table - stores metadata about uploaded files
  documents: defineTable({
    filename: v.string(),
    fileType: v.string(), // "pdf", "image", "audio", "video", "web", "youtube"
    uploadedAt: v.number(),
    storageId: v.optional(v.string()), // Convex Storage ID for the file
    status: v.union(
      v.literal("uploading"),
      v.literal("processing"),
      v.literal("completed"),
      v.literal("failed")
    ),
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    isPublic: v.optional(v.boolean()),
    tags: v.optional(v.array(v.string())),
    metadata: v.object({
      size: v.number(),
      pageCount: v.optional(v.number()),
      duration: v.optional(v.number()), // for audio/video
      url: v.optional(v.string()), // for web sources
      mimeType: v.optional(v.string()),
    }),
    error: v.optional(v.string()), // error message if processing failed
    processingStartedAt: v.optional(v.number()),
    processingCompletedAt: v.optional(v.number()),
  })
    .index("by_user", ["userId"])
    .index("by_workspace", ["workspaceId"])
    .index("by_status", ["status"])
    .index("by_user_and_status", ["userId", "status"])
    .index("by_workspace_and_status", ["workspaceId", "status"])
    .index("by_uploaded_at", ["uploadedAt"]),

  // Chunks table - stores text chunks extracted from documents
  chunks: defineTable({
    documentId: v.id("documents"),
    content: v.string(),
    chunkIndex: v.number(),
    embedding: v.optional(v.array(v.number())),
    pageNumber: v.optional(v.number()), // for PDFs
    timestampStart: v.optional(v.number()), // for audio/video
    timestampEnd: v.optional(v.number()), // for audio/video
    boundingBox: v.optional(
      v.object({
        x: v.number(),
        y: v.number(),
        w: v.number(),
        h: v.number(),
      })
    ), // for images/PDFs
    neo4jId: v.optional(v.string()), // ID in Neo4j for syncing
  })
    .index("by_document", ["documentId"])
    .index("by_document_and_index", ["documentId", "chunkIndex"]),

  // Entities table - stores extracted entities from documents
  entities: defineTable({
    name: v.string(),
    entityType: v.string(), // "PERSON", "ORG", "DATE", "LOCATION", etc.
    documentId: v.id("documents"),
    chunkIds: v.array(v.id("chunks")), // chunks where this entity appears
    metadata: v.optional(
      v.object({
        description: v.optional(v.string()),
        confidence: v.optional(v.number()),
        aliases: v.optional(v.array(v.string())),
      })
    ),
    neo4jId: v.optional(v.string()), // ID in Neo4j for syncing
  })
    .index("by_document", ["documentId"])
    .index("by_name", ["name"])
    .index("by_type", ["entityType"])
    .index("by_name_and_type", ["name", "entityType"]),

  // Citations table - stores references and citations
  citations: defineTable({
    queryId: v.optional(v.string()), // links to a specific query/answer
    sourceType: v.string(), // "pdf", "video", "audio", "web", "graph"
    sourceFile: v.string(), // filename or URL
    documentId: v.optional(v.id("documents")),
    chunkId: v.optional(v.id("chunks")),
    pageNumber: v.optional(v.number()),
    timestampStart: v.optional(v.number()),
    timestampEnd: v.optional(v.number()),
    url: v.optional(v.string()),
    snippet: v.string(), // the actual cited text
    relevanceScore: v.optional(v.number()), // how relevant this citation is
    sourceScore: v.optional(v.number()),
    rerankScore: v.optional(v.number()),
    sourceTitle: v.optional(v.string()),
    supportSpan: v.optional(v.string()),
  })
    .index("by_query", ["queryId"])
    .index("by_document", ["documentId"])
    .index("by_chunk", ["chunkId"]),

  // Jobs table - tracks async processing jobs
  jobs: defineTable({
    documentId: v.optional(v.id("documents")),
    jobType: v.string(), // "parsing", "embedding", "entity_extraction", "graph_building"
    status: v.union(
      v.literal("pending"),
      v.literal("running"),
      v.literal("completed"),
      v.literal("failed")
    ),
    progress: v.optional(v.number()), // 0-100
    createdAt: v.number(),
    updatedAt: v.number(),
    error: v.optional(v.string()),
    result: v.optional(v.any()), // job result data
  })
    .index("by_document", ["documentId"])
    .index("by_status", ["status"])
    .index("by_type", ["jobType"])
    .index("by_document_and_type", ["documentId", "jobType"]),

  // Queries table - stores user queries and their results
  queries: defineTable({
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    question: v.string(),
    answer: v.optional(v.string()),
    status: v.union(
      v.literal("pending"),
      v.literal("processing"),
      v.literal("completed"),
      v.literal("failed")
    ),
    createdAt: v.number(),
    completedAt: v.optional(v.number()),
    isBookmarked: v.optional(v.boolean()),
    metadata: v.optional(
      v.object({
        retrievalMethod: v.optional(v.string()), // "vector", "graph", "hybrid", "web"
        chunksUsed: v.optional(v.number()),
        processingTime: v.optional(v.number()),
        model: v.optional(v.string()),
        confidence: v.optional(v.number()),
        answerMode: v.optional(v.string()),
        grounded: v.optional(v.boolean()),
        expanded: v.optional(v.boolean()),
        reranked: v.optional(v.boolean()),
      })
    ),
  })
    .index("by_user", ["userId"])
    .index("by_workspace", ["workspaceId"])
    .index("by_status", ["status"])
    .index("by_user_and_status", ["userId", "status"])
    .index("by_workspace_and_status", ["workspaceId", "status"])
    .index("by_created_at", ["createdAt"]),

  // ============================================================================
  // CACHING & PERFORMANCE
  // ============================================================================

  // Query cache table - cache expensive AI queries
  queryCache: defineTable({
    questionHash: v.string(), // Hash of the question for lookup
    question: v.string(),
    answer: v.string(),
    citations: v.array(v.any()),
    metadata: v.optional(v.any()),
    hitCount: v.number(),
    createdAt: v.number(),
    lastAccessedAt: v.number(),
    expiresAt: v.optional(v.number()),
  })
    .index("by_hash", ["questionHash"])
    .index("by_expires_at", ["expiresAt"]),

  // ============================================================================
  // GRAPH VISUALIZATION
  // ============================================================================

  // Graph nodes - for visualization
  graphNodes: defineTable({
    nodeId: v.string(), // Unique node identifier
    nodeType: v.string(), // "document", "entity", "chunk", "topic"
    label: v.string(),
    documentId: v.optional(v.id("documents")),
    entityId: v.optional(v.id("entities")),
    chunkId: v.optional(v.id("chunks")),
    properties: v.optional(v.any()),
    createdAt: v.number(),
  })
    .index("by_node_id", ["nodeId"])
    .index("by_type", ["nodeType"])
    .index("by_document", ["documentId"]),

  // Graph edges - relationships between nodes
  graphEdges: defineTable({
    edgeId: v.string(),
    sourceNodeId: v.string(),
    targetNodeId: v.string(),
    relationshipType: v.string(), // "HAS_CHUNK", "MENTIONS", "RELATED_TO"
    weight: v.optional(v.number()),
    properties: v.optional(v.any()),
    createdAt: v.number(),
  })
    .index("by_source", ["sourceNodeId"])
    .index("by_target", ["targetNodeId"])
    .index("by_type", ["relationshipType"]),

  // ============================================================================
  // SHARED & COLLABORATION
  // ============================================================================

  // Invitations table - workspace team invitations
  invitations: defineTable({
    workspaceId: v.id("workspaces"),
    inviterUserId: v.id("users"),
    email: v.string(), // Email of the person being invited
    role: v.union(
      v.literal("viewer"),
      v.literal("member"),
      v.literal("admin")
    ),
    token: v.string(), // Unique invitation token
    status: v.union(
      v.literal("pending"),
      v.literal("accepted"),
      v.literal("declined"),
      v.literal("expired")
    ),
    expiresAt: v.number(),
    createdAt: v.number(),
    acceptedAt: v.optional(v.number()),
    declinedAt: v.optional(v.number()),
  })
    .index("by_workspace", ["workspaceId"])
    .index("by_email", ["email"])
    .index("by_token", ["token"])
    .index("by_status", ["status"])
    .index("by_email_and_workspace", ["email", "workspaceId"]),

  // Shares table - sharing documents/queries with others
  shares: defineTable({
    resourceType: v.string(), // "document", "query", "workspace"
    resourceId: v.string(),
    sharedBy: v.id("users"),
    sharedWith: v.optional(v.id("users")), // null for public shares
    accessLevel: v.union(v.literal("view"), v.literal("edit")),
    expiresAt: v.optional(v.number()),
    shareToken: v.string(), // For public sharing
    createdAt: v.number(),
  })
    .index("by_resource", ["resourceType", "resourceId"])
    .index("by_shared_with", ["sharedWith"])
    .index("by_token", ["shareToken"]),

  // ============================================================================
  // AUDIT & ACTIVITY LOG
  // ============================================================================

  // Activity log - track all user actions
  activityLog: defineTable({
    userId: v.id("users"),
    workspaceId: v.optional(v.id("workspaces")),
    action: v.string(), // "upload", "query", "delete", "share", etc.
    resourceType: v.optional(v.string()),
    resourceId: v.optional(v.string()),
    metadata: v.optional(v.any()),
    ipAddress: v.optional(v.string()),
    userAgent: v.optional(v.string()),
    timestamp: v.number(),
  })
    .index("by_user", ["userId"])
    .index("by_workspace", ["workspaceId"])
    .index("by_timestamp", ["timestamp"])
    .index("by_action", ["action"]),

  // ============================================================================
  // NOTIFICATIONS & WEBHOOKS
  // ============================================================================

  // Notifications table
  notifications: defineTable({
    userId: v.id("users"),
    type: v.string(), // "processing_complete", "quota_warning", "share_invite"
    title: v.string(),
    message: v.string(),
    link: v.optional(v.string()),
    isRead: v.boolean(),
    createdAt: v.number(),
    readAt: v.optional(v.number()),
  })
    .index("by_user", ["userId"])
    .index("by_user_and_read", ["userId", "isRead"])
    .index("by_created_at", ["createdAt"]),

  // Webhook configurations
  webhooks: defineTable({
    workspaceId: v.id("workspaces"),
    url: v.string(),
    events: v.array(v.string()), // ["document.completed", "query.completed"]
    secret: v.string(),
    isActive: v.boolean(),
    createdAt: v.number(),
    lastTriggeredAt: v.optional(v.number()),
  })
    .index("by_workspace", ["workspaceId"])
    .index("by_active", ["isActive"]),
});
