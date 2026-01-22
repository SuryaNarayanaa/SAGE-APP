# SAGE Convex API - Quick Reference Card

## 🎯 Essential Imports

```typescript
import { useQuery, useMutation, useAction } from "convex/react";
import { api } from "../convex/_generated/api";
import { Doc, Id } from "../convex/_generated/dataModel";
```

---
edit from nvim 
## 📚 Core APIs

### Users & Workspaces

| Function | Type | Purpose |
|----------|------|---------|
| `api.users.upsertUser` | Mutation | Create/update user on login |
| `api.users.getCurrentUser` | Query | Get current user data |
| `api.users.getWorkspace` | Query | Get workspace by ID |
| `api.users.getWorkspaceStats` | Query | Get workspace statistics |
| `api.users.createWorkspace` | Mutation | Create new workspace |
| `api.users.updateUserProfile` | Mutation | Update user profile |

### Documents

| Function | Type | Purpose |
|----------|------|---------|
| `api.documents.getUserDocuments` | Query | Get all user documents |
| `api.documents.getWorkspaceDocuments` | Query | Get workspace documents |
| `api.documents.getDocument` | Query | Get single document |
| `api.documents.uploadDocument` | Mutation | Save document metadata |
| `api.documents.deleteDocument` | Mutation | Delete document + related data |
| `api.documents.searchDocuments` | Query | Search documents by name/tags |

### File Storage

| Function | Type | Purpose |
|----------|------|---------|
| `api.storage.generateUploadUrl` | Mutation | Get URL for file upload |
| `api.storage.saveFileAfterUpload` | Mutation | Save file metadata |
| `api.storage.getFileUrl` | Query | Get file download URL |
| `api.storage.getUserStorageUsage` | Query | Get storage usage stats |
| `api.storage.checkStorageQuota` | Query | Check before upload |

### Chunks

| Function | Type | Purpose |
|----------|------|---------|
| `api.chunks.getDocumentChunks` | Query | Get all document chunks |
| `api.chunks.getChunksByPage` | Query | Get chunks for PDF page |
| `api.chunks.getChunksByTimeRange` | Query | Get chunks for video timestamp |
| `api.chunks.getChunkContext` | Query | Get chunk with surrounding chunks |
| `api.chunks.createChunks` | Mutation | Batch create chunks |

### Entities

| Function | Type | Purpose |
|----------|------|---------|
| `api.entities.getDocumentEntities` | Query | Get document entities |
| `api.entities.getEntitiesByType` | Query | Filter by type (PERSON, ORG, etc.) |
| `api.entities.searchEntities` | Query | Search entities by name |
| `api.entities.getRelatedEntities` | Query | Get related entities |

### Queries & Answers

| Function | Type | Purpose |
|----------|------|---------|
| `api.queries.createQuery` | Mutation | Create new query |
| `api.queries.getUserQueries` | Query | Get user query history |
| `api.queries.getQueryWithCitations` | Query | Get query + citations |
| `api.queries.updateQuery` | Mutation | Update with answer |

### Citations

| Function | Type | Purpose |
|----------|------|---------|
| `api.citations.getQueryCitations` | Query | Get citations for query |
| `api.citations.getCitationWithContext` | Query | Get citation + document |
| `api.citations.getQueryCitationStats` | Query | Get citation statistics |

### Search

| Function | Type | Purpose |
|----------|------|---------|
| `api.search.globalSearch` | Query | Search all content types |
| `api.search.searchDocuments` | Query | Advanced document search |
| `api.search.getCachedQuery` | Query | Check query cache |
| `api.search.getPaginatedDocuments` | Query | Paginated document list |

### Actions (AI)

| Function | Type | Purpose |
|----------|------|---------|
| `api.actions.triggerDocumentProcessing` | Action | Start AI processing |
| `api.actions.queryAI` | Action | Ask AI a question |
| `api.actions.checkAIServiceHealth` | Action | Check AI service status |

### Analytics & Quotas

| Function | Type | Purpose |
|----------|------|---------|
| `api.analytics.getUsageSummary` | Query | Get monthly usage |
| `api.analytics.checkQuota` | Query | Check quota limits |
| `api.analytics.getQuotaUsagePercentage` | Query | Get quota percentages |
| `api.analytics.trackUsage` | Mutation | Track resource usage |

### Notifications

| Function | Type | Purpose |
|----------|------|---------|
| `api.admin.getUserNotifications` | Query | Get user notifications |
| `api.admin.markNotificationRead` | Mutation | Mark as read |
| `api.admin.markAllNotificationsRead` | Mutation | Mark all as read |

### Admin

| Function | Type | Purpose |
|----------|------|---------|
| `api.admin.getSystemStats` | Query | System-wide stats (admin) |
| `api.admin.exportUserData` | Query | Export user data |
| `api.admin.getActivityLog` | Query | Get activity audit log |

---

## 🔥 Common Patterns

### File Upload

```tsx
// 1. Generate URL
const uploadUrl = await generateUploadUrl({});

// 2. Upload file
const response = await fetch(uploadUrl, {
  method: "POST",
  body: file,
});
const { storageId } = await response.json();

// 3. Save metadata
const docId = await saveFileAfterUpload({
  storageId,
  filename: file.name,
  fileType: "pdf",
  userId,
  workspaceId,
  metadata: { size: file.size, mimeType: file.type }
});

// 4. Trigger processing
await triggerDocumentProcessing({ documentId: docId });
```

### Real-Time Document List

```tsx
const documents = useQuery(api.documents.getWorkspaceDocuments, {
  workspaceId
});
// Auto-updates when documents change!
```

### Ask AI Question

```tsx
const queryAI = useAction(api.actions.queryAI);
const result = await queryAI({
  userId,
  question: "What is quantum computing?"
});
// Returns: { queryId, answer, citations }
```

### Search Everything

```tsx
const results = useQuery(api.search.globalSearch, {
  query: "machine learning",
  userId,
  workspaceId,
  contentTypes: ["documents", "chunks", "entities"],
  limit: 50
});
```

### Check Quota

```tsx
const quotaCheck = useQuery(api.analytics.checkQuota, {
  workspaceId,
  resourceType: "storage",
  quantity: fileSize
});

if (!quotaCheck.allowed) {
  alert("Quota exceeded!");
}
```

---

## 📊 Data Flow

```
User Action → Frontend
    ↓
Convex Mutation/Action
    ↓
Database Update
    ↓
Real-Time Query Update → Frontend Re-renders
```

---

## ⚡ Hooks

### useQuery - Read Data

```tsx
const data = useQuery(api.table.function, args);
// Returns: data | undefined
// Updates automatically when data changes
```

### useMutation - Write Data

```tsx
const mutate = useMutation(api.table.function);
await mutate(args);
// Returns: Promise<result>
```

### useAction - Call External APIs

```tsx
const doAction = useAction(api.actions.function);
const result = await doAction(args);
// Returns: Promise<result>
```

---

## 🎨 TypeScript Types

```typescript
import { Doc, Id } from "../convex/_generated/dataModel";

type User = Doc<"users">;
type Document = Doc<"documents">;
type Workspace = Doc<"workspaces">;

type UserId = Id<"users">;
type DocumentId = Id<"documents">;
```

---

## 🚨 Error Handling

```tsx
try {
  await mutation(args);
} catch (error) {
  console.error("Error:", error);
  // Show user-friendly message
}
```

---

## ✅ Best Practices

1. ✅ Check `if (data === undefined)` for loading
2. ✅ Use `"skip"` for conditional queries
3. ✅ Batch operations when possible
4. ✅ Check quotas before expensive ops
5. ✅ Use pagination for large lists
6. ✅ Debounce search inputs
7. ✅ Handle real-time updates gracefully

---

## 📦 Utility Functions

```typescript
// Format bytes
formatBytes(1024000) // "1000 KB"

// Format timestamp
formatTimestamp(125) // "2:05"

// Hash string (for caching)
hashString("query") // "abc123"

// Debounce
const debounced = useDebounce(value, 300);
```

---

## 🔗 Resources

- **Full API Docs:** `FRONTEND_INTEGRATION_GUIDE.md`
- **Features Guide:** `ENHANCED_README.md`
- **Implementation:** `IMPLEMENTATION_SUMMARY.md`
- **Convex Docs:** https://docs.convex.dev

---

## 📈 Status Values

### Document Status
- `uploading` - File being uploaded
- `processing` - AI processing in progress
- `completed` - Processing complete
- `failed` - Processing failed

### Query Status
- `pending` - Waiting to process
- `processing` - AI generating answer
- `completed` - Answer ready
- `failed` - Processing failed

### Job Status
- `pending` - Queued
- `running` - In progress
- `completed` - Done
- `failed` - Error occurred

---

## 🎯 Quick Start Checklist

- [ ] Install: `npm install convex`
- [ ] Setup ConvexProvider with Clerk
- [ ] Call `upsertUser` on login
- [ ] Create workspace for user
- [ ] Implement file upload flow
- [ ] Show documents list with real-time updates
- [ ] Add AI query interface
- [ ] Implement search
- [ ] Show notifications bell
- [ ] Display usage/quota meters

---

**Questions?** Check the detailed guides or Convex documentation!
