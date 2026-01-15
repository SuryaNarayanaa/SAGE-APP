# SAGE System Integration - Quick Reference

## 🔄 Data Flow Diagram

```
┌──────────────────────────────────────────────────────────────────────┐
│                           FRONTEND (React)                           │
│  - User uploads file                                                 │
│  - Displays documents, queries, citations                           │
│  - Real-time updates via Convex subscriptions                       │
└──────────────────────────────────────────────────────────────────────┘
                                  ↓ ↑
                    (Convex Client - WebSockets)
                                  ↓ ↑
┌──────────────────────────────────────────────────────────────────────┐
│                        CONVEX BACKEND (TypeScript)                   │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                      Convex Database                           │ │
│  │  - users, workspaces (multi-tenancy)                          │ │
│  │  - documents (metadata only)                                  │ │
│  │  - chunks, entities, citations (metadata + references)        │ │
│  │  - queries, jobs, quotas, notifications                       │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                    Convex File Storage                         │ │
│  │  - PDFs, images, audio, video files                           │ │
│  │  - generateUploadUrl() → frontend uploads                     │ │
│  │  - getFileUrl() → download links                              │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                         Actions                                │ │
│  │  - triggerDocumentProcessing() → calls Python                 │ │
│  │  - queryAI() → calls Python                                   │ │
│  └────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────┘
                    ↓                                ↑
        (HTTP POST to Python)        (HTTP POST Webhooks from Python)
                    ↓                                ↑
┌──────────────────────────────────────────────────────────────────────┐
│                    PYTHON AI SERVICE (FastAPI)                       │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                     API Endpoints                              │ │
│  │  POST /api/process - Process uploaded documents               │ │
│  │  POST /api/query - Answer questions                           │ │
│  │  POST /api/extract-entities - Extract named entities          │ │
│  │  POST /api/build-graph - Build knowledge graph                │ │
│  │  GET  /health - Health check                                  │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                   Processing Pipeline                          │ │
│  │  1. Download file from Convex Storage                         │ │
│  │  2. Parse (PDF/audio/video/image/web)                         │ │
│  │  3. Chunk text (semantic chunking)                            │ │
│  │  4. Generate embeddings (Sentence-Transformers)               │ │
│  │  5. Extract entities (Ollama LLM)                             │ │
│  │  6. Store in Neo4j                                            │ │
│  │  7. Callback to Convex with results                           │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                    Ollama (LLM)                                │ │
│  │  - Entity extraction                                           │ │
│  │  - Answer generation                                           │ │
│  │  - Relationship extraction                                     │ │
│  └────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────┘
                                  ↓ ↑
                         (Neo4j Driver Protocol)
                                  ↓ ↑
┌──────────────────────────────────────────────────────────────────────┐
│                          NEO4J GRAPH DATABASE                        │
│                                                                      │
│  Nodes:                                                              │
│  - SourceDocument (convex reference)                                │
│  - ContentChunk (with 384-dim vector embeddings)                   │
│  - Entity (PERSON, ORG, DATE, LOCATION, etc.)                      │
│                                                                      │
│  Relationships:                                                      │
│  - (Document)-[:HAS_CHUNK]->(Chunk)                                 │
│  - (Chunk)-[:MENTIONS]->(Entity)                                    │
│  - (Entity)-[:RELATED_TO]->(Entity)                                 │
│  - (Chunk)-[:SIMILAR_TO]->(Chunk) [vector similarity]              │
│                                                                      │
│  Indexes:                                                            │
│  - Vector index on Chunk.embedding (cosine similarity)             │
│  - Full-text index on Chunk.content                                │
│  - Unique constraints on node IDs                                   │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Request/Response Flow

### 1. Document Upload Flow

```
1. Frontend → Convex
   generateUploadUrl() → URL

2. Frontend → Convex Storage
   POST {file} to upload URL → storageId

3. Frontend → Convex
   saveFileAfterUpload({
     storageId,
     filename,
     fileType,
     userId,
     metadata
   }) → documentId

4. Frontend → Convex
   triggerDocumentProcessing({
     documentId
   })

5. Convex Action → Python
   POST /api/process
   {
     documentId,
     jobId,
     fileUrl,
     filename,
     fileType
   }

6. Python Processing:
   - Download file
   - Parse content
   - Chunk text
   - Generate embeddings
   - Extract entities
   - Store in Neo4j

7. Python → Convex Webhook
   POST /webhook/processing-complete
   {
     documentId,
     status: "completed",
     chunks: [...],
     entities: [...]
   }

8. Convex → Frontend (via subscription)
   Document status updated to "completed"
   Chunks and entities available
```

### 2. Query Flow

```
1. Frontend → Convex
   queryAI({
     userId,
     question
   })

2. Convex Action → Python
   POST /api/query
   {
     queryId,
     question,
     documentIds: [optional]
   }

3. Python Processing:
   - Generate query embedding
   - Vector search in Neo4j
   - Graph traversal for context
   - Optional web search
   - LLM answer generation
   - Citation extraction

4. Python → Convex (direct response)
   {
     queryId,
     answer: "...[1][2]",
     citations: [...],
     metadata: {...}
   }

5. Convex → Frontend (via subscription)
   Query updated with answer and citations
```

---

## 🔑 Key Integration Points

### Convex → Python Calls

| When | Endpoint | Trigger |
|------|----------|---------|
| File uploaded | `POST /api/process` | `triggerDocumentProcessing()` |
| User asks question | `POST /api/query` | `queryAI()` |
| Manual entity extraction | `POST /api/extract-entities` | Admin action |
| Graph visualization | `POST /api/build-graph` | On-demand |

### Python → Convex Callbacks

| When | Endpoint | Data |
|------|----------|------|
| Processing done | `POST /webhook/processing-complete` | chunks, entities |
| Progress update | `POST /webhook/job-status` | status, progress |

---

## 📦 Data Synchronization

### Convex Stores:
- ✅ Document metadata (filename, size, status)
- ✅ User/workspace data
- ✅ Chunk metadata (with Neo4j reference)
- ✅ Entity metadata (with Neo4j reference)
- ✅ Citations
- ✅ Query history

### Neo4j Stores:
- ✅ Full chunk content
- ✅ Vector embeddings (384-dim)
- ✅ Entity details
- ✅ Graph relationships
- ✅ Similarity scores

### References:
- Convex chunks have `neo4jId` field
- Neo4j chunks have `convexChunkId` field
- Bidirectional sync for updates

---

## 🎯 Responsibilities Matrix

| Task | Convex | Python | Neo4j |
|------|--------|--------|-------|
| User auth | ✅ | ❌ | ❌ |
| File storage | ✅ | ❌ | ❌ |
| Metadata storage | ✅ | ❌ | ❌ |
| Quota management | ✅ | ❌ | ❌ |
| Real-time updates | ✅ | ❌ | ❌ |
| File parsing | ❌ | ✅ | ❌ |
| Embeddings | ❌ | ✅ | ❌ |
| Entity extraction | ❌ | ✅ | ❌ |
| Answer generation | ❌ | ✅ | ❌ |
| Vector storage | ❌ | ❌ | ✅ |
| Vector search | ❌ | ✅ | ✅ |
| Graph relationships | ❌ | ✅ | ✅ |
| Graph traversal | ❌ | ✅ | ✅ |

---

## 🚀 Deployment Checklist

### Convex
- [ ] Deploy to Convex cloud
- [ ] Set environment variable: `AI_SERVICE_URL`
- [ ] Configure Clerk authentication
- [ ] Note deployment URL for Python

### Python
- [ ] Deploy FastAPI service
- [ ] Set environment variables (Neo4j, Ollama, Convex URL)
- [ ] Ensure accessible from Convex (public URL)
- [ ] Download ML models
- [ ] Test `/health` endpoint

### Neo4j
- [ ] Deploy Neo4j instance
- [ ] Run schema initialization script
- [ ] Create vector index
- [ ] Create full-text index
- [ ] Note credentials for Python

### Ollama
- [ ] Deploy Ollama service
- [ ] Pull required models (`llama3`, etc.)
- [ ] Test model availability
- [ ] Note host URL for Python

---

## 🔍 Testing Integration

### 1. Test Convex ↔ Python Communication

```bash
# Test Python health endpoint
curl http://localhost:8000/health

# Test Convex can reach Python
# (from Convex action console)
await fetch("http://your-python-url/health")
```

### 2. Test File Processing

```bash
# Trigger from Convex
const docId = await uploadDocument({...});
await triggerDocumentProcessing({ documentId: docId });

# Check Python logs
# Check Neo4j for new nodes
# Check Convex for chunks/entities
```

### 3. Test Query Pipeline

```bash
# Ask question from frontend
const result = await queryAI({
  userId,
  question: "What is AI?"
});

# Verify:
# - Python received request
# - Neo4j vector search executed
# - Answer generated with citations
# - Convex updated
# - Frontend displays answer
```

---

## 📝 Common Issues & Solutions

### Issue: Python can't reach Convex webhook

**Solution:**
- Ensure Convex URL is correct (ends in `.convex.site`)
- Check CORS if calling from browser
- Verify webhook endpoint exists

### Issue: File download fails

**Solution:**
- Check file URL is valid and not expired
- Ensure Python has network access
- Verify file size is within limits

### Issue: Neo4j vector search returns no results

**Solution:**
- Verify vector index is created
- Check embedding dimensions match (384)
- Ensure chunks were stored with embeddings
- Test with simple Cypher query first

### Issue: Real-time updates not working

**Solution:**
- This is automatic in Convex
- Ensure useQuery is used (not useAction)
- Check Convex dev server is running
- Verify subscription is active

---

## 📚 Documentation Files

1. **FRONTEND_INTEGRATION_GUIDE.md** - Complete API reference for React developers
2. **API_QUICK_REFERENCE.md** - Cheat sheet for common operations
3. **PYTHON_BACKEND_SPECIFICATION.md** - This document for Python team
4. **ENHANCED_README.md** - SaaS features guide
5. **IMPLEMENTATION_SUMMARY.md** - Architecture overview

---

**Need help?** Check the relevant documentation file or test each integration point independently!
