# SAGE Convex Backend - Frontend Integration Guide

> **Complete API Reference for Frontend Developers**

## 📋 Table of Contents

1. [Quick Start](#quick-start)
2. [Authentication Setup](#authentication-setup)
3. [Data Models & Schema](#data-models--schema)
4. [API Functions Reference](#api-functions-reference)
5. [Common Workflows](#common-workflows)
6. [Real-Time Updates](#real-time-updates)
7. [File Upload & Storage](#file-upload--storage)
8. [Search & Filtering](#search--filtering)
9. [Error Handling](#error-handling)
10. [TypeScript Types](#typescript-types)
11. [Best Practices](#best-practices)

---

## 🚀 Quick Start

### Installation

```bash
npm install convex
```

### Setup Convex Client

```tsx
// src/main.tsx
import { ConvexProvider, ConvexReactClient } from "convex/react";

const convex = new ConvexReactClient(import.meta.env.VITE_CONVEX_URL);

function App() {
  return (
    <ConvexProvider client={convex}>
      <YourApp />
    </ConvexProvider>
  );
}
```

### Environment Variables

```env
VITE_CONVEX_URL=https://your-deployment.convex.cloud
```

---

## 🔐 Authentication Setup

### With Clerk (Recommended)

```tsx
// src/main.tsx
import { ClerkProvider, useAuth } from "@clerk/clerk-react";
import { ConvexProviderWithClerk } from "convex/react-clerk";

const CLERK_PUBLISHABLE_KEY = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY;

<ClerkProvider publishableKey={CLERK_PUBLISHABLE_KEY}>
  <ConvexProviderWithClerk client={convex} useAuth={useAuth}>
    <App />
  </ConvexProviderWithClerk>
</ClerkProvider>
```

### User Setup Hook

```tsx
// src/hooks/useUserSetup.ts
import { useUser } from "@clerk/clerk-react";
import { useMutation } from "convex/react";
import { api } from "../convex/_generated/api";
import { useEffect } from "react";

export function useUserSetup() {
  const { user, isSignedIn } = useUser();
  const upsertUser = useMutation(api.users.upsertUser);

  useEffect(() => {
    if (isSignedIn && user) {
      upsertUser({
        email: user.emailAddresses[0].emailAddress,
        name: user.fullName || user.username || "Unknown",
        clerkUserId: user.id,
        avatarUrl: user.imageUrl,
      });
    }
  }, [isSignedIn, user]);
}
```

---

## 📊 Data Models & Schema

### Core Tables

#### 1. **users**
```typescript
{
  _id: Id<"users">,
  email: string,
  name: string,
  avatarUrl?: string,
  clerkUserId?: string,
  role: "user" | "admin" | "owner",
  workspaceId?: Id<"workspaces">,
  createdAt: number,
  lastLoginAt?: number,
  isActive: boolean,
  metadata?: {
    bio?: string,
    company?: string,
    location?: string
  }
}
```

#### 2. **workspaces**
```typescript
{
  _id: Id<"workspaces">,
  name: string,
  slug: string,
  ownerId: Id<"users">,
  plan: "free" | "pro" | "enterprise",
  createdAt: number,
  settings?: {
    allowPublicSharing?: boolean,
    defaultRetentionDays?: number,
    maxUploadSizeMB?: number
  }
}
```

#### 3. **documents**
```typescript
{
  _id: Id<"documents">,
  filename: string,
  fileType: "pdf" | "image" | "audio" | "video" | "web" | "youtube",
  uploadedAt: number,
  storageId?: string,
  status: "uploading" | "processing" | "completed" | "failed",
  userId: Id<"users">,
  workspaceId?: Id<"workspaces">,
  isPublic?: boolean,
  tags?: string[],
  metadata: {
    size: number,
    pageCount?: number,
    duration?: number,
    url?: string,
    mimeType?: string
  },
  error?: string,
  processingStartedAt?: number,
  processingCompletedAt?: number
}
```

#### 4. **chunks**
```typescript
{
  _id: Id<"chunks">,
  documentId: Id<"documents">,
  content: string,
  chunkIndex: number,
  pageNumber?: number,        // For PDFs
  timestampStart?: number,    // For audio/video
  timestampEnd?: number,
  boundingBox?: {             // For images/PDFs
    x: number,
    y: number,
    w: number,
    h: number
  },
  neo4jId?: string
}
```

#### 5. **entities**
```typescript
{
  _id: Id<"entities">,
  name: string,
  entityType: string,  // "PERSON", "ORG", "DATE", "LOCATION", etc.
  documentId: Id<"documents">,
  chunkIds: Id<"chunks">[],
  metadata?: {
    description?: string,
    confidence?: number,
    aliases?: string[]
  },
  neo4jId?: string
}
```

#### 6. **queries**
```typescript
{
  _id: Id<"queries">,
  userId: Id<"users">,
  workspaceId?: Id<"workspaces">,
  question: string,
  answer?: string,
  status: "pending" | "processing" | "completed" | "failed",
  createdAt: number,
  completedAt?: number,
  isBookmarked?: boolean,
  metadata?: {
    retrievalMethod?: string,  // "vector", "graph", "hybrid", "web"
    chunksUsed?: number,
    processingTime?: number,
    model?: string
  }
}
```

#### 7. **citations**
```typescript
{
  _id: Id<"citations">,
  queryId?: string,
  sourceType: string,  // "pdf", "video", "audio", "web", "graph"
  sourceFile: string,
  documentId?: Id<"documents">,
  chunkId?: Id<"chunks">,
  pageNumber?: number,
  timestampStart?: number,
  timestampEnd?: number,
  url?: string,
  snippet: string,
  relevanceScore?: number
}
```

#### 8. **notifications**
```typescript
{
  _id: Id<"notifications">,
  userId: Id<"users">,
  type: string,  // "processing_complete", "quota_warning", "share_invite"
  title: string,
  message: string,
  link?: string,
  isRead: boolean,
  createdAt: number,
  readAt?: number
}
```

---

## 🔌 API Functions Reference

### User Management (`api.users`)

#### Query Functions

```typescript
// Get current user
const user = useQuery(api.users.getCurrentUser, { 
  userId 
});

// Get user by Clerk ID
const user = useQuery(api.users.getUserByClerkId, { 
  clerkUserId: "clerk_xxx" 
});

// Get workspace
const workspace = useQuery(api.users.getWorkspace, { 
  workspaceId 
});

// Get workspace by slug
const workspace = useQuery(api.users.getWorkspaceBySlug, { 
  slug: "acme-corp" 
});

// Get user's workspaces
const workspaces = useQuery(api.users.getUserWorkspaces, { 
  userId 
});

// Get workspace members
const members = useQuery(api.users.getWorkspaceMembers, { 
  workspaceId 
});

// Get workspace statistics
const stats = useQuery(api.users.getWorkspaceStats, { 
  workspaceId 
});
```

#### Mutation Functions

```typescript
// Create or update user (called automatically on login)
const upsertUser = useMutation(api.users.upsertUser);
await upsertUser({
  email: "user@example.com",
  name: "John Doe",
  clerkUserId: "clerk_xxx",
  avatarUrl: "https://..."
});

// Update user profile
const updateProfile = useMutation(api.users.updateUserProfile);
await updateProfile({
  userId,
  name: "Jane Doe",
  avatarUrl: "https://...",
  metadata: {
    bio: "Software Engineer",
    company: "Acme Corp",
    location: "San Francisco"
  }
});

// Create workspace
const createWorkspace = useMutation(api.users.createWorkspace);
const workspaceId = await createWorkspace({
  name: "My Workspace",
  ownerId: userId,
  slug: "my-workspace"  // optional
});

// Update workspace
const updateWorkspace = useMutation(api.users.updateWorkspace);
await updateWorkspace({
  workspaceId,
  name: "Updated Name",
  settings: {
    allowPublicSharing: true,
    defaultRetentionDays: 90,
    maxUploadSizeMB: 100
  }
});

// Upgrade workspace plan
const upgradePlan = useMutation(api.users.upgradeWorkspacePlan);
await upgradePlan({
  workspaceId,
  plan: "pro"  // "free" | "pro" | "enterprise"
});
```

---

### Document Management (`api.documents`)

#### Query Functions

```typescript
// Get all user documents
const documents = useQuery(api.documents.getUserDocuments, { 
  userId 
});

// Get workspace documents
const documents = useQuery(api.documents.getWorkspaceDocuments, { 
  workspaceId 
});

// Get documents by status
const documents = useQuery(api.documents.getUserDocumentsByStatus, {
  userId,
  status: "completed"  // "uploading" | "processing" | "completed" | "failed"
});

// Get single document
const document = useQuery(api.documents.getDocument, { 
  documentId 
});

// Get document with all chunks
const docWithChunks = useQuery(api.documents.getDocumentWithChunks, { 
  documentId 
});

// Get document statistics
const stats = useQuery(api.documents.getDocumentStats, { 
  documentId 
});
// Returns: { document, chunkCount, entityCount, citationCount }

// Search documents
const results = useQuery(api.documents.searchDocuments, {
  userId,
  workspaceId,  // optional
  searchTerm: "AI research"
});
```

#### Mutation Functions

```typescript
// Upload document (after file is uploaded to storage)
const uploadDocument = useMutation(api.documents.uploadDocument);
const documentId = await uploadDocument({
  filename: "report.pdf",
  fileType: "pdf",
  userId,
  workspaceId,
  storageId: "storage_xxx",
  isPublic: false,
  tags: ["research", "AI"],
  metadata: {
    size: 1024000,
    pageCount: 50,
    mimeType: "application/pdf"
  }
});

// Update document status
const updateStatus = useMutation(api.documents.updateDocumentStatus);
await updateStatus({
  documentId,
  status: "completed",
  error: undefined  // optional error message
});

// Delete document (cascades to chunks, entities, etc.)
const deleteDocument = useMutation(api.documents.deleteDocument);
await deleteDocument({ documentId });
```

---

### File Storage (`api.storage`)

#### File Upload Workflow

```typescript
// Step 1: Generate upload URL
const generateUploadUrl = useMutation(api.storage.generateUploadUrl);
const uploadUrl = await generateUploadUrl({});

// Step 2: Upload file
const result = await fetch(uploadUrl, {
  method: "POST",
  headers: { "Content-Type": file.type },
  body: file,
});
const { storageId } = await result.json();

// Step 3: Save file metadata
const saveFile = useMutation(api.storage.saveFileAfterUpload);
const documentId = await saveFile({
  storageId,
  filename: file.name,
  fileType: getFileType(file),
  userId,
  workspaceId,
  metadata: {
    size: file.size,
    mimeType: file.type
  }
});
```

#### Query Functions

```typescript
// Get file URL
const fileUrl = useQuery(api.storage.getFileUrl, { 
  storageId 
});

// Get storage usage
const usage = useQuery(api.storage.getUserStorageUsage, { 
  userId 
});
// Returns: { totalDocuments, totalBytes, totalMB }

// Check quota before upload
const quotaCheck = useQuery(api.storage.checkStorageQuota, {
  userId,
  workspaceId,
  fileSize: file.size
});
// Returns: { allowed, used, limit, remaining }
```

---

### Chunks (`api.chunks`)

#### Query Functions

```typescript
// Get all chunks for document
const chunks = useQuery(api.chunks.getDocumentChunks, { 
  documentId 
});

// Get single chunk
const chunk = useQuery(api.chunks.getChunk, { 
  chunkId 
});

// Get chunks by page (for PDFs)
const chunks = useQuery(api.chunks.getChunksByPage, {
  documentId,
  pageNumber: 5
});

// Get chunks by timestamp (for audio/video)
const chunks = useQuery(api.chunks.getChunksByTimeRange, {
  documentId,
  startTime: 120,  // seconds
  endTime: 180
});

// Get chunk with context (surrounding chunks)
const context = useQuery(api.chunks.getChunkContext, {
  chunkId,
  contextSize: 2  // chunks before and after
});
// Returns: { chunk, contextChunks, currentIndex }

// Search chunks
const results = useQuery(api.chunks.searchChunks, {
  documentId,  // optional
  searchTerm: "machine learning"
});
```

#### Mutation Functions

```typescript
// Create single chunk
const createChunk = useMutation(api.chunks.createChunk);
await createChunk({
  documentId,
  content: "chunk text...",
  chunkIndex: 0,
  pageNumber: 1,  // optional
  neo4jId: "neo4j_xxx"  // optional
});

// Batch create chunks (more efficient)
const createChunks = useMutation(api.chunks.createChunks);
await createChunks({
  chunks: [
    { documentId, content: "...", chunkIndex: 0 },
    { documentId, content: "...", chunkIndex: 1 },
    // ...
  ]
});
```

---

### Entities (`api.entities`)

#### Query Functions

```typescript
// Get document entities
const entities = useQuery(api.entities.getDocumentEntities, { 
  documentId 
});

// Get entities by type
const people = useQuery(api.entities.getEntitiesByType, {
  entityType: "PERSON",
  documentId  // optional
});

// Get entity with chunks
const entityData = useQuery(api.entities.getEntityWithChunks, { 
  entityId 
});
// Returns: { ...entity, chunks: [...] }

// Search entities
const results = useQuery(api.entities.searchEntities, {
  searchTerm: "Einstein",
  entityType: "PERSON",  // optional
  documentId  // optional
});

// Get entity types for document
const types = useQuery(api.entities.getDocumentEntityTypes, { 
  documentId 
});
// Returns: [{ type: "PERSON", count: 5 }, ...]

// Get related entities
const related = useQuery(api.entities.getRelatedEntities, { 
  entityId 
});

// Get entities for a chunk
const entities = useQuery(api.entities.getChunkEntities, { 
  chunkId 
});
```

---

### Queries & Answers (`api.queries`)

#### Query Functions

```typescript
// Get user queries
const queries = useQuery(api.queries.getUserQueries, {
  userId,
  limit: 50  // optional
});

// Get workspace queries
const queries = useQuery(api.queries.getWorkspaceQueries, {
  workspaceId,
  limit: 50
});

// Get single query
const query = useQuery(api.queries.getQuery, { 
  queryId 
});

// Get query with citations
const queryData = useQuery(api.queries.getQueryWithCitations, { 
  queryId 
});
// Returns: { ...query, citations: [...] }
```

#### Mutation Functions

```typescript
// Create query
const createQuery = useMutation(api.queries.createQuery);
const queryId = await createQuery({
  userId,
  workspaceId,
  question: "What is machine learning?"
});

// Update query with answer
const updateQuery = useMutation(api.queries.updateQuery);
await updateQuery({
  queryId,
  answer: "Machine learning is...",
  status: "completed",
  metadata: {
    retrievalMethod: "hybrid",
    chunksUsed: 10,
    processingTime: 2.5,
    model: "llama3"
  }
});

// Delete query
const deleteQuery = useMutation(api.queries.deleteQuery);
await deleteQuery({ queryId });
```

---

### Citations (`api.citations`)

#### Query Functions

```typescript
// Get citations for a query
const citations = useQuery(api.citations.getQueryCitations, { 
  queryId 
});

// Get citation with full context
const citationData = useQuery(api.citations.getCitationWithContext, { 
  citationId 
});
// Returns: { citation, document, chunk }

// Get citations by source type
const pdfCitations = useQuery(api.citations.getCitationsBySourceType, {
  sourceType: "pdf",
  queryId  // optional
});

// Get citation statistics
const stats = useQuery(api.citations.getQueryCitationStats, { 
  queryId 
});
// Returns: { totalCitations, sourceTypeCounts, avgRelevanceScore }
```

---

### Search (`api.search`)

#### Global Search

```typescript
const searchResults = useQuery(api.search.globalSearch, {
  query: "artificial intelligence",
  userId,
  workspaceId,  // optional
  contentTypes: ["documents", "chunks", "entities", "queries"],
  limit: 50
});

// Returns array of:
// [
//   { type: "document", id, title, preview, timestamp, data },
//   { type: "chunk", id, title, preview, timestamp, data },
//   { type: "entity", id, title, preview, timestamp, data },
//   { type: "query", id, title, preview, timestamp, data }
// ]
```

#### Advanced Document Search

```typescript
const documents = useQuery(api.search.searchDocuments, {
  query: "research paper",
  userId,
  workspaceId,
  fileType: "pdf",  // optional
  status: "completed",  // optional
  tags: ["AI", "ML"],  // optional
  dateFrom: startTimestamp,  // optional
  dateTo: endTimestamp,  // optional
  paginationOpts: { numItems: 20, cursor: null }
});
```

#### Query Caching

```typescript
// Check cache (automatic in queryAI action)
const cached = useQuery(api.search.getCachedQuery, { 
  questionHash: hashString(question) 
});

// Get cache statistics
const stats = useQuery(api.search.getCacheStats, {});
// Returns: { totalEntries, activeEntries, expiredEntries, totalHits, averageHits }
```

---

### Notifications (`api.admin`)

#### Query Functions

```typescript
// Get user notifications
const notifications = useQuery(api.admin.getUserNotifications, {
  userId,
  unreadOnly: true  // optional
});
```

#### Mutation Functions

```typescript
// Mark notification as read
const markRead = useMutation(api.admin.markNotificationRead);
await markRead({ notificationId });

// Mark all as read
const markAllRead = useMutation(api.admin.markAllNotificationsRead);
await markAllRead({ userId });
```

---

### Analytics (`api.analytics`)

#### Usage Tracking

```typescript
// Get usage summary
const usage = useQuery(api.analytics.getUsageSummary, {
  workspaceId,
  billingPeriod: "2024-01"  // YYYY-MM format
});
// Returns: { period, summary: { documents: { count, total }, ... }, totalRecords }

// Get usage history
const history = useQuery(api.analytics.getUsageHistory, {
  userId,
  workspaceId,  // optional
  resourceType: "documents",  // optional
  limit: 100
});
```

#### Quota Management

```typescript
// Get quotas
const quotas = useQuery(api.analytics.getQuotas, {
  userId,
  workspaceId  // optional
});

// Check quota
const check = useQuery(api.analytics.checkQuota, {
  workspaceId,
  resourceType: "queries",
  quantity: 1
});
// Returns: { allowed, used, limit, remaining, percentUsed, resetAt }

// Get quota usage percentage
const usage = useQuery(api.analytics.getQuotaUsagePercentage, {
  workspaceId
});
// Returns: [{ resourceType, used, limit, percentUsed, remaining, resetAt }, ...]
```

---

### Actions (AI Integration) (`api.actions`)

#### Trigger Document Processing

```typescript
const triggerProcessing = useAction(api.actions.triggerDocumentProcessing);
const result = await triggerProcessing({
  documentId,
  processingType: "full"  // optional: "full", "parsing", "embedding", "entities"
});
// Returns: { success, jobId, message }
```

#### Query AI

```typescript
const queryAI = useAction(api.actions.queryAI);
const result = await queryAI({
  userId,
  question: "What is quantum computing?",
  documentIds: [doc1, doc2]  // optional: limit to specific documents
});
// Returns: { queryId, answer, citations }
```

#### Check AI Service Health

```typescript
const checkHealth = useAction(api.actions.checkAIServiceHealth);
const health = await checkHealth({});
// Returns: { healthy: true/false, ...serviceInfo }
```

---

### Graph Visualization (`api.advanced`)

```typescript
// Get graph data
const graph = useQuery(api.advanced.getGraphVisualization, {
  documentId,  // optional
  userId,  // optional
  workspaceId,  // optional
  maxNodes: 100
});
// Returns: { nodes: [...], edges: [...] }
```

---

### Admin Functions (`api.admin`)

**Note:** These require admin role

```typescript
// Get system statistics
const stats = useQuery(api.admin.getSystemStats, { 
  userId: adminUserId 
});

// Get all users
const users = useQuery(api.admin.getAllUsers, {
  adminUserId,
  limit: 100
});

// Export user data
const exportData = useQuery(api.admin.exportUserData, {
  userId,
  includeDocuments: true,
  includeQueries: true,
  includeEntities: true
});
```

---

## 🎯 Common Workflows

### 1. File Upload Workflow

```tsx
// components/FileUpload.tsx
import { useMutation } from "convex/react";
import { api } from "../convex/_generated/api";
import { useState } from "react";

export function FileUpload({ userId, workspaceId }) {
  const [uploading, setUploading] = useState(false);
  const generateUploadUrl = useMutation(api.storage.generateUploadUrl);
  const saveFile = useMutation(api.storage.saveFileAfterUpload);
  const triggerProcessing = useAction(api.actions.triggerDocumentProcessing);

  const handleFileUpload = async (file: File) => {
    try {
      setUploading(true);

      // Step 1: Generate upload URL
      const uploadUrl = await generateUploadUrl({});

      // Step 2: Upload file to Convex storage
      const result = await fetch(uploadUrl, {
        method: "POST",
        headers: { "Content-Type": file.type },
        body: file,
      });
      const { storageId } = await result.json();

      // Step 3: Save file metadata
      const documentId = await saveFile({
        storageId,
        filename: file.name,
        fileType: getFileType(file),
        userId,
        workspaceId,
        tags: [],
        metadata: {
          size: file.size,
          mimeType: file.type,
        },
      });

      // Step 4: Trigger AI processing
      await triggerProcessing({
        documentId,
        processingType: "full",
      });

      console.log("Upload complete!", documentId);
    } catch (error) {
      console.error("Upload failed:", error);
    } finally {
      setUploading(false);
    }
  };

  return (
    <input
      type="file"
      onChange={(e) => e.target.files?.[0] && handleFileUpload(e.target.files[0])}
      disabled={uploading}
    />
  );
}

function getFileType(file: File): string {
  const ext = file.name.split('.').pop()?.toLowerCase();
  const mimeType = file.type;
  
  if (mimeType.startsWith('image/')) return 'image';
  if (mimeType.startsWith('audio/')) return 'audio';
  if (mimeType.startsWith('video/')) return 'video';
  if (ext === 'pdf' || mimeType === 'application/pdf') return 'pdf';
  
  return 'document';
}
```

### 2. Document List with Real-Time Updates

```tsx
// components/DocumentList.tsx
import { useQuery } from "convex/react";
import { api } from "../convex/_generated/api";

export function DocumentList({ workspaceId }) {
  const documents = useQuery(api.documents.getWorkspaceDocuments, {
    workspaceId,
  });

  if (!documents) return <div>Loading...</div>;

  return (
    <div>
      {documents.map((doc) => (
        <DocumentCard key={doc._id} document={doc} />
      ))}
    </div>
  );
}

function DocumentCard({ document }) {
  return (
    <div className="document-card">
      <h3>{document.filename}</h3>
      <StatusBadge status={document.status} />
      <p>Uploaded: {new Date(document.uploadedAt).toLocaleDateString()}</p>
      <p>Size: {formatBytes(document.metadata.size)}</p>
      {document.tags && (
        <div className="tags">
          {document.tags.map((tag) => (
            <span key={tag} className="tag">{tag}</span>
          ))}
        </div>
      )}
    </div>
  );
}

function StatusBadge({ status }) {
  const colors = {
    uploading: "blue",
    processing: "yellow",
    completed: "green",
    failed: "red",
  };

  return (
    <span className={`status status-${colors[status]}`}>
      {status}
    </span>
  );
}
```

### 3. AI Query with Citations

```tsx
// components/QueryInterface.tsx
import { useState } from "react";
import { useAction, useQuery } from "convex/react";
import { api } from "../convex/_generated/api";

export function QueryInterface({ userId, workspaceId }) {
  const [question, setQuestion] = useState("");
  const [queryId, setQueryId] = useState(null);
  
  const queryAI = useAction(api.actions.queryAI);
  const queryData = useQuery(
    api.queries.getQueryWithCitations,
    queryId ? { queryId } : "skip"
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    const result = await queryAI({
      userId,
      question,
      // documentIds: [] // optional: limit to specific docs
    });
    
    setQueryId(result.queryId);
    setQuestion("");
  };

  return (
    <div>
      <form onSubmit={handleSubmit}>
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question..."
        />
        <button type="submit">Ask</button>
      </form>

      {queryData && (
        <div className="answer">
          <h3>Answer:</h3>
          <p>{queryData.answer}</p>
          
          <h4>Sources:</h4>
          <div className="citations">
            {queryData.citations.map((citation, idx) => (
              <Citation key={idx} citation={citation} index={idx + 1} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Citation({ citation, index }) {
  const document = useQuery(
    api.documents.getDocument,
    citation.documentId ? { documentId: citation.documentId } : "skip"
  );

  return (
    <div className="citation">
      <span className="citation-number">[{index}]</span>
      <div>
        <strong>{citation.sourceFile}</strong>
        {citation.pageNumber && <span> - Page {citation.pageNumber}</span>}
        {citation.timestampStart && (
          <span> - {formatTimestamp(citation.timestampStart)}</span>
        )}
        <p className="snippet">{citation.snippet}</p>
      </div>
    </div>
  );
}
```

### 4. Search Interface

```tsx
// components/GlobalSearch.tsx
import { useState } from "react";
import { useQuery } from "convex/react";
import { api } from "../convex/_generated/api";

export function GlobalSearch({ userId, workspaceId }) {
  const [searchQuery, setSearchQuery] = useState("");
  const [contentTypes, setContentTypes] = useState([
    "documents",
    "chunks",
    "entities",
    "queries",
  ]);

  const results = useQuery(
    api.search.globalSearch,
    searchQuery
      ? {
          query: searchQuery,
          userId,
          workspaceId,
          contentTypes,
          limit: 50,
        }
      : "skip"
  );

  return (
    <div>
      <input
        type="search"
        value={searchQuery}
        onChange={(e) => setSearchQuery(e.target.value)}
        placeholder="Search everything..."
      />

      <div className="filters">
        {["documents", "chunks", "entities", "queries"].map((type) => (
          <label key={type}>
            <input
              type="checkbox"
              checked={contentTypes.includes(type)}
              onChange={(e) => {
                if (e.target.checked) {
                  setContentTypes([...contentTypes, type]);
                } else {
                  setContentTypes(contentTypes.filter((t) => t !== type));
                }
              }}
            />
            {type}
          </label>
        ))}
      </div>

      {results && (
        <div className="results">
          {results.map((result) => (
            <SearchResult key={result.id} result={result} />
          ))}
        </div>
      )}
    </div>
  );
}

function SearchResult({ result }) {
  return (
    <div className={`result result-${result.type}`}>
      <span className="type-badge">{result.type}</span>
      <h4>{result.title}</h4>
      <p>{result.preview}</p>
      <small>{new Date(result.timestamp).toLocaleString()}</small>
    </div>
  );
}
```

### 5. Workspace Dashboard

```tsx
// components/WorkspaceDashboard.tsx
import { useQuery } from "convex/react";
import { api } from "../convex/_generated/api";

export function WorkspaceDashboard({ workspaceId }) {
  const stats = useQuery(api.users.getWorkspaceStats, { workspaceId });
  const usage = useQuery(api.analytics.getQuotaUsagePercentage, { workspaceId });
  const recentActivity = useQuery(api.admin.getActivityLog, {
    workspaceId,
    limit: 10,
  });

  if (!stats || !usage) return <div>Loading...</div>;

  return (
    <div className="dashboard">
      <h2>Workspace Dashboard</h2>

      <div className="stats-grid">
        <StatCard title="Documents" value={stats.documentCount} />
        <StatCard title="Queries" value={stats.queryCount} />
        <StatCard title="Members" value={stats.memberCount} />
        <StatCard
          title="Storage"
          value={formatBytes(stats.totalStorage)}
        />
      </div>

      <div className="quota-section">
        <h3>Usage & Quotas</h3>
        {usage.map((quota) => (
          <QuotaBar key={quota.resourceType} quota={quota} />
        ))}
      </div>

      <div className="activity-section">
        <h3>Recent Activity</h3>
        {recentActivity?.map((activity) => (
          <ActivityItem key={activity._id} activity={activity} />
        ))}
      </div>
    </div>
  );
}

function QuotaBar({ quota }) {
  return (
    <div className="quota-bar">
      <div className="quota-header">
        <span>{quota.resourceType}</span>
        <span>{quota.percentUsed}%</span>
      </div>
      <div className="progress-bar">
        <div
          className="progress-fill"
          style={{ width: `${quota.percentUsed}%` }}
        />
      </div>
      <div className="quota-details">
        <span>{quota.used} / {quota.limit}</span>
        {quota.resetAt && (
          <span>Resets: {new Date(quota.resetAt).toLocaleDateString()}</span>
        )}
      </div>
    </div>
  );
}
```

### 6. Notifications Bell

```tsx
// components/NotificationsBell.tsx
import { useState } from "react";
import { useQuery, useMutation } from "convex/react";
import { api } from "../convex/_generated/api";

export function NotificationsBell({ userId }) {
  const [isOpen, setIsOpen] = useState(false);
  
  const notifications = useQuery(api.admin.getUserNotifications, {
    userId,
    unreadOnly: false,
  });
  
  const markAsRead = useMutation(api.admin.markNotificationRead);
  const markAllAsRead = useMutation(api.admin.markAllNotificationsRead);

  const unreadCount = notifications?.filter((n) => !n.isRead).length || 0;

  return (
    <div className="notifications">
      <button
        className="bell-button"
        onClick={() => setIsOpen(!isOpen)}
      >
        🔔
        {unreadCount > 0 && <span className="badge">{unreadCount}</span>}
      </button>

      {isOpen && (
        <div className="notifications-dropdown">
          <div className="dropdown-header">
            <h3>Notifications</h3>
            {unreadCount > 0 && (
              <button onClick={() => markAllAsRead({ userId })}>
                Mark all read
              </button>
            )}
          </div>

          <div className="notifications-list">
            {notifications?.map((notification) => (
              <div
                key={notification._id}
                className={`notification ${!notification.isRead ? "unread" : ""}`}
                onClick={() => {
                  if (!notification.isRead) {
                    markAsRead({ notificationId: notification._id });
                  }
                  if (notification.link) {
                    window.location.href = notification.link;
                  }
                }}
              >
                <strong>{notification.title}</strong>
                <p>{notification.message}</p>
                <small>
                  {new Date(notification.createdAt).toLocaleString()}
                </small>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
```

### 7. Document Viewer with Citations

```tsx
// components/DocumentViewer.tsx
import { useQuery } from "convex/react";
import { api } from "../convex/_generated/api";
import { useState } from "react";

export function DocumentViewer({ documentId }) {
  const [currentPage, setCurrentPage] = useState(1);
  
  const document = useQuery(api.documents.getDocument, { documentId });
  const chunks = useQuery(api.chunks.getChunksByPage, {
    documentId,
    pageNumber: currentPage,
  });
  const fileUrl = useQuery(
    api.storage.getFileUrl,
    document?.storageId ? { storageId: document.storageId } : "skip"
  );

  if (!document) return <div>Loading...</div>;

  return (
    <div className="document-viewer">
      <div className="viewer-header">
        <h2>{document.filename}</h2>
        <StatusBadge status={document.status} />
      </div>

      {document.fileType === "pdf" && fileUrl && (
        <div className="pdf-viewer">
          <iframe src={fileUrl} />
          
          <div className="page-controls">
            <button
              onClick={() => setCurrentPage(Math.max(1, currentPage - 1))}
              disabled={currentPage === 1}
            >
              Previous
            </button>
            <span>
              Page {currentPage} / {document.metadata.pageCount}
            </span>
            <button
              onClick={() =>
                setCurrentPage(
                  Math.min(document.metadata.pageCount, currentPage + 1)
                )
              }
              disabled={currentPage === document.metadata.pageCount}
            >
              Next
            </button>
          </div>
        </div>
      )}

      <div className="chunks-panel">
        <h3>Chunks on this page</h3>
        {chunks?.map((chunk) => (
          <ChunkCard key={chunk._id} chunk={chunk} />
        ))}
      </div>
    </div>
  );
}
```

---

## ⚡ Real-Time Updates

All Convex queries automatically update in real-time when data changes!

```tsx
// This component automatically re-renders when:
// - New documents are uploaded
// - Document status changes
// - Documents are deleted
function DocumentList({ workspaceId }) {
  const documents = useQuery(api.documents.getWorkspaceDocuments, {
    workspaceId,
  });

  // No polling needed! Data is always fresh
  return (
    <div>
      {documents?.map((doc) => (
        <div key={doc._id}>{doc.filename}</div>
      ))}
    </div>
  );
}
```

### Optimistic Updates

```tsx
const uploadDocument = useMutation(api.documents.uploadDocument);

// With optimistic updates
const handleUpload = async (file) => {
  // Show loading state immediately
  setUploading(true);
  
  try {
    await uploadDocument({ /* ... */ });
    // UI automatically updates via real-time subscription
  } catch (error) {
    // Handle error
  } finally {
    setUploading(false);
  }
};
```

---

## 🚨 Error Handling

```tsx
import { useQuery, useMutation } from "convex/react";
import { api } from "../convex/_generated/api";

function MyComponent() {
  const [error, setError] = useState(null);
  const uploadDocument = useMutation(api.documents.uploadDocument);

  const handleUpload = async (file) => {
    try {
      setError(null);
      
      // Check quota first
      const quotaCheck = await checkStorageQuota({
        userId,
        fileSize: file.size,
      });

      if (!quotaCheck.allowed) {
        throw new Error("Storage quota exceeded");
      }

      await uploadDocument({ /* ... */ });
    } catch (err) {
      setError(err.message);
      console.error("Upload error:", err);
    }
  };

  return (
    <div>
      {error && <div className="error">{error}</div>}
      {/* ... */}
    </div>
  );
}
```

### Common Error Scenarios

1. **Quota Exceeded**
```tsx
const quotaCheck = useQuery(api.analytics.checkQuota, {
  workspaceId,
  resourceType: "queries",
  quantity: 1,
});

if (quotaCheck && !quotaCheck.allowed) {
  return <div>Quota exceeded. Upgrade your plan.</div>;
}
```

2. **Unauthorized Access**
```tsx
const workspace = useQuery(api.users.getWorkspace, { workspaceId });

if (!workspace) {
  return <div>Workspace not found or access denied</div>;
}
```

3. **Processing Failed**
```tsx
const document = useQuery(api.documents.getDocument, { documentId });

if (document?.status === "failed") {
  return (
    <div className="error">
      Processing failed: {document.error}
      <button onClick={() => retryProcessing(documentId)}>
        Retry
      </button>
    </div>
  );
}
```

---

## 📘 TypeScript Types

All types are automatically generated in `convex/_generated/dataModel.d.ts`:

```typescript
import { Doc, Id } from "../convex/_generated/dataModel";

// Use Doc<TableName> for document types
type User = Doc<"users">;
type Document = Doc<"documents">;
type Query = Doc<"queries">;

// Use Id<TableName> for ID types
type UserId = Id<"users">;
type DocumentId = Id<"documents">;

// Example component props
interface DocumentCardProps {
  document: Doc<"documents">;
  onDelete: (id: Id<"documents">) => void;
}

function DocumentCard({ document, onDelete }: DocumentCardProps) {
  return (
    <div>
      <h3>{document.filename}</h3>
      <button onClick={() => onDelete(document._id)}>Delete</button>
    </div>
  );
}
```

### API Function Types

```typescript
import { api } from "../convex/_generated/api";
import type { FunctionReference } from "convex/server";

// Type-safe function calls
const uploadDocument: FunctionReference<
  "mutation",
  "public",
  { filename: string; /* ... */ },
  Promise<Id<"documents">>
> = api.documents.uploadDocument;
```

---

## ✅ Best Practices

### 1. Always Check Loading States

```tsx
const documents = useQuery(api.documents.getUserDocuments, { userId });

if (documents === undefined) {
  return <LoadingSpinner />;
}

if (documents.length === 0) {
  return <EmptyState />;
}

return <DocumentList documents={documents} />;
```

### 2. Use Conditional Queries ("skip")

```tsx
const document = useQuery(
  api.documents.getDocument,
  documentId ? { documentId } : "skip"  // Don't query if no documentId
);
```

### 3. Batch Operations

```tsx
// ❌ Don't do this
for (const chunk of chunks) {
  await createChunk(chunk);
}

// ✅ Do this instead
await createChunks({ chunks });
```

### 4. Check Quotas Before Operations

```tsx
const handleUpload = async (file) => {
  const quotaCheck = await checkStorageQuota({
    userId,
    fileSize: file.size,
  });

  if (!quotaCheck.allowed) {
    showError("Storage quota exceeded");
    return;
  }

  // Proceed with upload
  await uploadFile(file);
};
```

### 5. Use Pagination for Large Lists

```tsx
const [paginationResult, setPagination] = useState({ cursor: null });

const documents = useQuery(api.search.getPaginatedDocuments, {
  userId,
  paginationOpts: {
    numItems: 20,
    cursor: paginationResult.cursor,
  },
});

const loadMore = () => {
  if (documents?.continueCursor) {
    setPagination({ cursor: documents.continueCursor });
  }
};
```

### 6. Handle Real-Time Updates Gracefully

```tsx
const documents = useQuery(api.documents.getUserDocuments, { userId });

// Documents will update automatically, but you might want to:
// - Show a toast notification
// - Scroll to new items
// - Highlight changes

useEffect(() => {
  if (documents && prevDocuments) {
    const newDocs = documents.filter(
      (doc) => !prevDocuments.find((prev) => prev._id === doc._id)
    );
    
    if (newDocs.length > 0) {
      showToast(`${newDocs.length} new document(s) added`);
    }
  }
  setPrevDocuments(documents);
}, [documents]);
```

### 7. Optimize Search

```tsx
// Debounce search input
const [searchTerm, setSearchTerm] = useState("");
const debouncedSearch = useDebounce(searchTerm, 300);

const results = useQuery(
  api.search.globalSearch,
  debouncedSearch
    ? { query: debouncedSearch, userId, limit: 20 }
    : "skip"
);
```

### 8. Handle File Downloads

```tsx
const fileUrl = useQuery(
  api.storage.getFileUrl,
  storageId ? { storageId } : "skip"
);

const handleDownload = () => {
  if (fileUrl) {
    const a = document.createElement("a");
    a.href = fileUrl;
    a.download = filename;
    a.click();
  }
};
```

---

## 🎯 Quick Reference

### Most Common Operations

```typescript
// Upload file
const uploadUrl = await generateUploadUrl({});
const { storageId } = await uploadFile(uploadUrl, file);
const docId = await saveFileAfterUpload({ storageId, ... });

// Get documents
const docs = useQuery(api.documents.getWorkspaceDocuments, { workspaceId });

// Search
const results = useQuery(api.search.globalSearch, { query, userId });

// Ask AI
const answer = await queryAI({ userId, question });

// Check quota
const quota = useQuery(api.analytics.checkQuota, { workspaceId, resourceType, quantity });

// Get notifications
const notifications = useQuery(api.admin.getUserNotifications, { userId });
```

---

## 🆘 Troubleshooting

### Query Returns Undefined

```tsx
// Query is still loading
if (data === undefined) {
  return <Loading />;
}

// Query returned null/empty
if (data === null) {
  return <NotFound />;
}
```

### Mutation Not Updating UI

```tsx
// Convex automatically updates queries
// Just make sure you're using useQuery for the data

const documents = useQuery(api.documents.getUserDocuments, { userId });
// This will automatically update when uploadDocument completes!
```

### "Too many items" Error

```tsx
// Use pagination
const docs = useQuery(api.search.getPaginatedDocuments, {
  userId,
  paginationOpts: { numItems: 20, cursor: null },
});
```

---

## 📦 Helper Utilities

```typescript
// Format file size
function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 Bytes";
  const k = 1024;
  const sizes = ["Bytes", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + " " + sizes[i];
}

// Format timestamp
function formatTimestamp(seconds: number): string {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const secs = Math.floor(seconds % 60);
  
  if (hours > 0) {
    return `${hours}:${minutes.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  }
  return `${minutes}:${secs.toString().padStart(2, "0")}`;
}

// Hash string (for query caching)
function hashString(str: string): string {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    const char = str.charCodeAt(i);
    hash = (hash << 5) - hash + char;
    hash = hash & hash;
  }
  return hash.toString(36);
}

// Debounce hook
function useDebounce<T>(value: T, delay: number): T {
  const [debouncedValue, setDebouncedValue] = useState(value);

  useEffect(() => {
    const handler = setTimeout(() => setDebouncedValue(value), delay);
    return () => clearTimeout(handler);
  }, [value, delay]);

  return debouncedValue;
}
```

---

## 🎓 Summary

This Convex backend provides a complete, production-ready API for your SAGE platform with:

- ✅ **150+ API functions** across 16 modules
- ✅ **Real-time synchronization** for all data
- ✅ **Multi-tenant architecture** with workspaces
- ✅ **File storage** with quotas and limits
- ✅ **Full-text search** across all content
- ✅ **AI integration** with caching
- ✅ **Analytics** and usage tracking
- ✅ **Notifications** and activity logs
- ✅ **Type-safe** with full TypeScript support

All functions are documented, tested, and ready for integration!

---

**Need help?** Check the `ENHANCED_README.md` for detailed feature documentation or `IMPLEMENTATION_SUMMARY.md` for architecture overview.
