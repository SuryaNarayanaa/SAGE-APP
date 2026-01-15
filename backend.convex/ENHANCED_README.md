# SAGE Convex Backend - Enterprise SaaS Edition

This is the enhanced Convex backend for the SAGE (Strategic AI for Goal Driven Enterprises) multimodal Graph RAG system, built as a production-ready SaaS platform.

## 🚀 Overview

The Convex backend is a comprehensive, enterprise-grade solution providing:
- **Multi-tenant architecture** with workspaces
- **User authentication** and role-based access control
- **Real-time data synchronization** for all operations
- **File storage management** with quotas
- **Usage tracking** and analytics
- **Rate limiting** and quota management  
- **Full-text search** across all data types
- **Query caching** for performance
- **API key management** for external integrations
- **Admin dashboard** functions
- **Data export** and backup capabilities
- **Graph visualization** support
- **Activity logging** and audit trails
- **Notifications** system

## 📊 Architecture

### Database Schema (19 Tables)

#### Core Data Models
- **documents** - File metadata and processing status
- **chunks** - Text chunks extracted from documents
- **entities** - Extracted entities (PERSON, ORG, etc.)
- **citations** - Source references with precise locations
- **jobs** - Async processing job tracking
- **queries** - User queries and AI-generated answers

#### User Management
- **users** - User accounts with roles (user/admin/owner)
- **workspaces** - Multi-tenant workspaces with plans
- **apiKeys** - API keys for external access

#### SaaS Features
- **usage** - Usage tracking by resource type
- **quotas** - Rate limits and usage quotas
- **queryCache** - Cached AI query results

#### Graph & Visualization
- **graphNodes** - Nodes for knowledge graph visualization
- **graphEdges** - Relationships between nodes

#### Collaboration
- **shares** - Document/query sharing
- **activityLog** - Audit trail of all actions
- **notifications** - User notifications
- **webhooks** - Webhook configurations

## 📁 File Structure

```
convex/
├── schema.ts              # Complete database schema (19 tables)
├── users.ts               # User & workspace management (20+ functions)
├── documents.ts           # Document operations (10+ functions)
├── chunks.ts              # Chunk operations (13+ functions)
├── entities.ts            # Entity operations (12+ functions)
├── citations.ts           # Citation management (13+ functions)
├── jobs.ts                # Job tracking (14+ functions)
├── queries.ts             # Query management (7+ functions)
├── storage.ts             # File storage (10+ functions)
├── analytics.ts           # Usage tracking & quotas (15+ functions)
├── search.ts              # Search & caching (10+ functions)
├── advanced.ts            # API keys & graph visualization (8+ functions)
├── admin.ts               # Admin & export functions (12+ functions)
├── actions.ts             # Python AI service integration (6+ functions)
├── http.ts                # HTTP webhooks and endpoints (4 routes)
└── helpers.ts             # Utility functions (25+ helpers)
```

**Total:** 16 TypeScript files, 150+ functions, ~5,000 lines of code

## 🔑 Key Features

### 1. Multi-Tenancy & User Management

```typescript
// Create workspace
const workspaceId = await upsertUser({
  email: "user@example.com",
  name: "John Doe",
  clerkUserId: "clerk_123"
});

// Get workspace stats
const stats = await getWorkspaceStats({ workspaceId });
```

### 2. File Storage with Quotas

```typescript
// Generate upload URL
const uploadUrl = await generateUploadUrl({});

// Check quota before upload
const quotaCheck = await checkStorageQuota({
  userId,
  fileSize: 10485760 // 10MB
});

// Save file after upload
const documentId = await saveFileAfterUpload({
  storageId,
  filename,
  fileType,
  userId,
  metadata: { size, mimeType }
});
```

### 3. Usage Tracking & Analytics

```typescript
// Track usage automatically
await trackUsage({
  userId,
  workspaceId,
  resourceType: "documents",
  action: "upload",
  quantity: 1
});

// Get usage summary
const summary = await getUsageSummary({
  workspaceId,
  billingPeriod: "2024-01"
});
```

### 4. Global Search

```typescript
// Search across all content types
const results = await globalSearch({
  query: "machine learning",
  userId,
  workspaceId,
  contentTypes: ["documents", "chunks", "entities", "queries"],
  limit: 50
});
```

### 5. Query Caching

```typescript
// Check cache first
const questionHash = hashQuestion(question);
const cached = await getCachedQuery({ questionHash });

if (!cached) {
  // Generate answer
  const answer = await queryAI({ userId, question });
  
  // Cache for next time
  await cacheQuery({
    questionHash,
    question,
    answer,
    citations,
    ttlHours: 24
  });
}
```

### 6. API Key Management

```typescript
// Generate API key
const { apiKey, keyPrefix } = await generateApiKey({
  userId,
  workspaceId,
  name: "Production API",
  scopes: ["read:documents", "write:queries"],
  expiresInDays: 90
});

// Validate API key (internal)
const validation = await validateApiKey({ apiKey });
```

### 7. Graph Visualization

```typescript
// Get graph data for visualization
const graph = await getGraphVisualization({
  documentId,
  maxNodes: 100
});

// Returns: { nodes: [...], edges: [...] }
```

### 8. Admin Functions

```typescript
// Get system stats (admin only)
const systemStats = await getSystemStats({ userId: adminId });

// Export user data
const exportData = await exportUserData({
  userId,
  includeDocuments: true,
  includeQueries: true,
  includeEntities: true
});
```

## 🔌 HTTP Endpoints

All endpoints at `https://<deployment-name>.convex.site`

### Webhooks (for Python AI service)

```bash
POST /webhook/processing-complete
POST /webhook/job-status
```

### Utilities

```bash
GET  /health
GET  /files/url?storageId=<id>
```

## 📈 Usage Limits & Quotas

### Default Free Tier Limits

- **Storage:** 1GB
- **Documents:** 100
- **Queries:** 1,000/month
- **API Calls:** 10,000/month

### Setting Custom Quotas

```typescript
await setQuota({
  workspaceId,
  resourceType: "storage",
  limit: 10 * 1024 * 1024 * 1024, // 10GB
  period: "monthly"
});
```

## 🔐 Security Features

1. **Role-Based Access Control** - User, Admin, Owner roles
2. **API Key Authentication** - Scoped permissions
3. **Workspace Isolation** - Complete data separation
4. **Activity Logging** - Full audit trail
5. **Rate Limiting** - Quota enforcement
6. **Secure File Storage** - Convex's built-in security

## 📊 Monitoring & Analytics

### Activity Logging

```typescript
// Log every action
await logActivity({
  userId,
  workspaceId,
  action: "document.upload",
  resourceType: "document",
  resourceId: documentId,
  ipAddress,
  userAgent
});

// Query activity log
const activities = await getActivityLog({
  workspaceId,
  action: "document.upload",
  limit: 100
});
```

### Notifications

```typescript
// Create notification
await createNotification({
  userId,
  type: "processing_complete",
  title: "Document Processed",
  message: "Your document has been successfully processed",
  link: `/documents/${documentId}`
});

// Get user notifications
const notifications = await getUserNotifications({
  userId,
  unreadOnly: true
});
```

## 🚦 Rate Limiting

```typescript
// Check quota before operation
const quotaCheck = await checkQuota({
  workspaceId,
  resourceType: "queries",
  quantity: 1
});

if (!quotaCheck.allowed) {
  throw new Error("Quota exceeded");
}

// Perform operation...

// Usage is tracked automatically
```

## 🔄 Real-Time Updates

All queries automatically re-run when data changes:

```typescript
// In React component
const documents = useQuery(api.documents.getWorkspaceDocuments, {
  workspaceId
});

// Automatically updates when:
// - New document uploaded
// - Document status changes
// - Document deleted
```

## 📥 Data Export

### User Data Export

```typescript
const exportData = await exportUserData({
  userId,
  includeDocuments: true,
  includeQueries: true,
  includeEntities: true
});

// Returns complete JSON export
```

### Workspace Export

```typescript
const workspaceExport = await exportWorkspaceData({
  workspaceId,
  userId
});
```

## 🎯 Search & Discovery

### Global Search

```typescript
const results = await globalSearch({
  query: "AI research",
  userId,
  workspaceId,
  contentTypes: ["documents", "queries"],
  limit: 50
});

// Returns unified results from all sources
```

### Advanced Document Search

```typescript
const documents = await searchDocuments({
  query: "research paper",
  userId,
  fileType: "pdf",
  status: "completed",
  tags: ["AI", "ML"],
  dateFrom: startDate,
  dateTo: endDate,
  paginationOpts: { numItems: 20, cursor: null }
});
```

## 🔧 Development

### Setup

```bash
cd backend.convex
npm install
npx convex dev
```

### Environment Variables

Set in Convex Dashboard:

```
AI_SERVICE_URL=http://localhost:8000
```

### Deployment

```bash
npx convex deploy
```

## 📚 Integration Examples

### With React

```typescript
import { useQuery, useMutation } from "convex/react";
import { api } from "../convex/_generated/api";

function MyComponent() {
  const documents = useQuery(api.documents.getWorkspaceDocuments, {
    workspaceId
  });
  
  const uploadDocument = useMutation(api.documents.uploadDocument);
  
  const handleUpload = async (file) => {
    // Get upload URL
    const uploadUrl = await generateUploadUrl({});
    
    // Upload file
    const result = await fetch(uploadUrl, {
      method: "POST",
      body: file
    });
    
    const { storageId } = await result.json();
    
    // Save metadata
    await uploadDocument({
      filename: file.name,
      fileType: getFileType(file),
      userId,
      workspaceId,
      storageId,
      metadata: { size: file.size, mimeType: file.type }
    });
  };
}
```

### With API Keys

```bash
curl -H "Authorization: Bearer sk_xxx..." \
  https://your-deployment.convex.site/api/query
```

## 🎓 Best Practices

1. **Always check quotas** before expensive operations
2. **Use batch operations** when possible (createChunks vs createChunk)
3. **Leverage caching** for frequently asked questions
4. **Log important activities** for audit trails
5. **Set appropriate TTLs** for cached data
6. **Use pagination** for large result sets
7. **Monitor usage** to prevent quota overruns
8. **Clean up old data** periodically

## 📈 Performance Optimization

- **Query caching** reduces AI service calls
- **Indexed queries** for fast lookups
- **Batch operations** minimize round trips
- **Pagination** for large datasets
- **Lazy loading** for graph visualization

## 🆘 Troubleshooting

### Quota Exceeded

```typescript
const quotas = await getQuotaUsagePercentage({ workspaceId });
// Check which resources are at limit
```

### Slow Queries

```typescript
// Use pagination
const results = await getPaginatedDocuments({
  userId,
  paginationOpts: { numItems: 50, cursor: null }
});

// Use caching
const cached = await getCachedQuery({ questionHash });
```

### Storage Issues

```typescript
const storage = await getWorkspaceStorageUsage({ workspaceId });
// Check storage breakdown
```

## 📄 License

MIT

---

## 📊 Summary

✅ **19 Database Tables**  
✅ **16 TypeScript Files**  
✅ **150+ Functions**  
✅ **~5,000 Lines of Code**  
✅ **Production-Ready SaaS Platform**

Ready for deployment with enterprise-grade features including multi-tenancy, analytics, rate limiting, caching, search, and comprehensive API.
