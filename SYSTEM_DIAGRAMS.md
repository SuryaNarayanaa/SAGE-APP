# SAGE System Integration Diagrams

## 1. Overall Architecture

```
╔═════════════════════════════════════════════════════════════════════════════╗
║                            USER'S BROWSER                                  ║
║                        (React Vite App)                                     ║
║                   http://localhost:5173                                     ║
║                                                                             ║
║  ┌─────────────────────────────────────────────────────────────────────┐   ║
║  │ Components:                                                         │   ║
║  │ • Document Upload Form                                             │   ║
║  │ • File List with Real-time Status                                 │   ║
║  │ • Query Interface (Ask Questions)                                 │   ║
║  │ • Search Bar (Global Search)                                      │   ║
║  │ • Knowledge Graph Visualization                                   │   ║
║  │ • User Dashboard                                                  │   ║
║  └─────────────────────────────────────────────────────────────────────┘   ║
╚═══════════════════════════════════════════════════════════════════════════════╝
                                    ↓
                     WebSocket (Real-time via Convex)
                                    ↓
╔═════════════════════════════════════════════════════════════════════════════╗
║                        CONVEX BACKEND                                       ║
║              (Cloud-hosted at convex.site)                                  ║
║                                                                             ║
║  ┌────────────────────────────────────────────────────────────────────┐    ║
║  │ Database Tables:                                                   │    ║
║  │ • users          • workspaces      • documents      • chunks       │    ║
║  │ • entities       • queries         • citations      • jobs         │    ║
║  │ • notifications  • activityLog     • apiKeys        • usageRecords │    ║
║  └────────────────────────────────────────────────────────────────────┘    ║
║                                                                             ║
║  ┌────────────────────────────────────────────────────────────────────┐    ║
║  │ Functions (Queries, Mutations, Actions):                           │    ║
║  │ • Queries: getUserDocuments, getQuery, etc. (read-only)           │    ║
║  │ • Mutations: uploadDocument, deleteChunk, etc. (write)            │    ║
║  │ • Actions: triggerProcessing, queryAI (calls Python service)      │    ║
║  └────────────────────────────────────────────────────────────────────┘    ║
║                                                                             ║
║  ┌────────────────────────────────────────────────────────────────────┐    ║
║  │ File Storage (Blob):                                               │    ║
║  │ • PDFs, Images, Audio, Video files                                │    ║
║  │ • Accessible via URLs for download                               │    ║
║  └────────────────────────────────────────────────────────────────────┘    ║
╚═════════════════════════════════════════════════════════════════════════════╝
                    ↓ HTTP (Actions)          ↓ HTTP (Webhooks)
                    │                         │
        ┌───────────┴─────────────────────────┴──────────┐
        │                                                 │
        ↓                                                 ↓
╔═══════════════════════════════════════╗    ╔════════════════════════════════╗
║    PYTHON AI SERVICE                  ║    ║   (Webhook Callbacks Back)     ║
║  http://localhost:8000                ║    ║   - Processing complete        ║
║  (FastAPI)                            ║    ║   - Job status updates         ║
║                                       ║    ║   - Query results              ║
║ ┌──────────────────────────────────┐ ║    ╚════════════════════════════════╝
║ │ Endpoints:                       │ ║
║ │ • GET  /health                   │ ║
║ │ • POST /api/process              │ ║
║ │ • POST /api/query                │ ║
║ │ • POST /api/extract-entities     │ ║
║ │ • POST /api/build-graph          │ ║
║ └──────────────────────────────────┘ ║
║                                       ║
║ ┌──────────────────────────────────┐ ║
║ │ Components:                      │ ║
║ │ • File Parsers (PDF, OCR, etc.) │ ║
║ │ • Text Chunking Service         │ ║
║ │ • Embeddings Generator          │ ║
║ │ • Entity Extractor (NER)        │ ║
║ │ • Knowledge Graph Builder       │ ║
║ │ • Vector & Graph Search         │ ║
║ │ • Answer Synthesizer            │ ║
║ └──────────────────────────────────┘ ║
╚═══════════════════════════════════════╝
        ↓ Bolt Protocol          ↓ HTTP REST
        │                        │
   ┌────┴────────────┬──────────┴──────┐
   ↓                 ↓                  ↓
┌──────────────┐  ┌──────────────┐  ┌───────────────┐
│   NEO4J      │  │   OLLAMA     │  │  TAVILY WEB   │
│              │  │   (LLM)      │  │  SEARCH       │
│ Documents    │  │              │  │  (Optional)   │
│ Chunks       │  │ Models:      │  │               │
│ Entities     │  │ • llama3     │  │ Recent info   │
│ Relations    │  │ • mistral    │  │ web context   │
│              │  │ • neural-chat│  │               │
│ localhost:   │  │              │  │               │
│ 7687 (Bolt)  │  │ localhost:   │  │ api.tavily.   │
│ 7474 (Web)   │  │ 11434 (HTTP) │  │ com           │
└──────────────┘  └──────────────┘  └───────────────┘
```

---

## 2. Document Processing Flow

```
USER UPLOADS FILE
       ↓
   ┌───────────────────────────────────────────┐
   │  FRONTEND (React)                         │
   │  - Show upload dialog                     │
   │  - Display progress bar                   │
   │  - File: document.pdf (100MB)             │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  CONVEX STORAGE                           │
   │  - Upload file to Convex Blob Storage     │
   │  - Generate download URL                  │
   │  - storageId: "abc123xyz"                 │
   │  - URL: https://...convex.cloud/...      │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  CONVEX DATABASE                          │
   │  - Create document record                 │
   │  - documentId: "doc_789"                  │
   │  - status: "uploading"                    │
   │  - Trigger action                         │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  CONVEX ACTION                            │
   │  - triggerDocumentProcessing()            │
   │  - HTTP POST to AI Service                │
   │  - Pass file URL + metadata               │
   │  - Return jobId                           │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  AI SERVICE /api/process (FastAPI)        │
   │  - Receive processing request             │
   │  - Return 200 OK (async)                  │
   └───────────────────────────────────────────┘
       ↓  (Background task)
   ┌───────────────────────────────────────────┐
   │  STEP 1: DOWNLOAD FILE                    │
   │  - Download from fileUrl                  │
   │  - Save temporarily                       │
   │  - Update job status: 10%                 │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 2: PARSE FILE                       │
   │  - Detect file type (PDF)                 │
   │  - Use appropriate parser:                │
   │    • PyMuPDF for PDF text                 │
   │    • Camelot for tables                   │
   │    • Tesseract for OCR (if needed)       │
   │  - Extract text + metadata                │
   │  - Update job status: 30%                 │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 3: CHUNK TEXT                       │
   │  - Split into overlapping chunks          │
   │  - chunk_size: 1000 tokens                │
   │  - overlap: 200 tokens                    │
   │  - Create 150 chunks                      │
   │  - Update job status: 40%                 │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 4: GENERATE EMBEDDINGS              │
   │  - Use sentence-transformers model        │
   │  - all-MiniLM-L6-v2 (384-dim vectors)     │
   │  - Each chunk → embedding                 │
   │  - 150 chunks × 384 dims = vectors        │
   │  - Update job status: 60%                 │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 5: EXTRACT ENTITIES                 │
   │  - Use Ollama LLM (llama3)                 │
   │  - Named Entity Recognition (NER)         │
   │  - Extract: PERSON, ORG, DATE, LOC, etc. │
   │  - Link entities to chunks                │
   │  - Confidence scores                      │
   │  - Update job status: 75%                 │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 6: STORE IN NEO4J                   │
   │  - Create Document node                   │
   │  - Create 150 Chunk nodes                 │
   │  - Create Entity nodes                    │
   │  - Create relationships:                  │
   │    • (Doc)-[:HAS_CHUNK]->(Chunk)         │
   │    • (Chunk)-[:MENTIONS]->(Entity)       │
   │  - Store vector embeddings                │
   │  - Build indices for search               │
   │  - Update job status: 90%                 │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 7: WEBHOOK CALLBACK                 │
   │  - HTTP POST to Convex                    │
   │  - Send all chunks + entities             │
   │  - Include neo4jId for each               │
   │  - status: "completed"                    │
   │  - Update job status: 95%                 │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  CONVEX WEBHOOK HANDLER                   │
   │  - Receive processing results             │
   │  - Store chunks in database               │
   │  - Store entities in database             │
   │  - Update document:                       │
   │    • status: "completed"                  │
   │    • processedAt: timestamp               │
   │  - Send completion notification           │
   │  - Broadcast real-time update             │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  FRONTEND (Real-time Update)              │
   │  - Receive notification                   │
   │  - Update UI:                             │
   │    • Status: "✓ Completed"                │
   │    • Show chunk count                     │
   │    • Show entity count                    │
   │    • Enable query button                  │
   │  - Hide progress bar                      │
   └───────────────────────────────────────────┘
```

---

## 3. Query Processing Flow

```
USER ASKS QUESTION
       ↓
   ┌───────────────────────────────────────────┐
   │  FRONTEND (React)                         │
   │  - Input: "What is quantum computing?"   │
   │  - Show loading spinner                   │
   │  - Create query record                    │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  CONVEX ACTION                            │
   │  - queryAI() action                       │
   │  - HTTP POST to AI Service                │
   │  - Pass question + documentIds            │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  AI SERVICE /api/query (FastAPI)          │
   │  - Receive question                       │
   │  - Return 200 OK (async)                  │
   └───────────────────────────────────────────┘
       ↓  (Background processing)
   ┌───────────────────────────────────────────┐
   │  STEP 1: GENERATE QUERY EMBEDDING         │
   │  - Encode question using same model       │
   │  - all-MiniLM-L6-v2                       │
   │  - Result: 384-dim vector                 │
   │  - Query vector ready for search          │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 2: VECTOR SEARCH                    │
   │  - Query Neo4j vector index               │
   │  - Find top-K similar chunks              │
   │  - Similarity: cosine distance            │
   │  - Return top 10 chunks with scores       │
   │  - Example: [0.92, 0.88, 0.85, ...]      │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 3: GRAPH SEARCH                     │
   │  - Traverse entity relationships          │
   │  - Find related entities (2-hop)          │
   │  - Get additional context                 │
   │  - Combine with vector results            │
   │  - Hybrid ranking                         │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 4: OPTIONAL WEB SEARCH              │
   │  - Call Tavily API                        │
   │  - Get recent web results                 │
   │  - Augment with current info              │
   │  - (Only if needed)                       │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 5: PREPARE CONTEXT                  │
   │  - Combine top chunks + entities          │
   │  - Sort by relevance                      │
   │  - Truncate to max tokens (2000)          │
   │  - Create citation markers [1][2][3]     │
   │  - Format for LLM prompt                  │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 6: GENERATE ANSWER                  │
   │  - Use Ollama (llama3)                    │
   │  - System prompt: "Answer as expert"      │
   │  - User prompt: Question + Context        │
   │  - Generate completion with citations    │
   │  - Include [1], [2], [3] markers         │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 7: MAP CITATIONS                    │
   │  - For each citation marker [1]           │
   │  - Find source chunk                      │
   │  - Get document name + page number        │
   │  - Include snippet                        │
   │  - Calculate confidence score             │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  STEP 8: RETURN TO CONVEX                 │
   │  - HTTP response with:                    │
   │    • answer: full text                    │
   │    • citations: [{...}, {...}, ...]      │
   │    • metadata: retrieval_method, time    │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  CONVEX UPDATE                            │
   │  - Update query record                    │
   │  - Store answer                           │
   │  - Store citations                        │
   │  - Set status: "completed"                │
   │  - Broadcast real-time update             │
   └───────────────────────────────────────────┘
       ↓
   ┌───────────────────────────────────────────┐
   │  FRONTEND (Real-time Display)             │
   │  - Hide loading spinner                   │
   │  - Display answer text                    │
   │  - Show citations:                        │
   │    [1] research-paper.pdf - Page 42       │
   │    [2] book-chapter-5.pdf - Page 87       │
   │  - Add "Bookmark" button                  │
   │  - Enable follow-up questions             │
   └───────────────────────────────────────────┘
```

---

## 4. Data Models & Storage

```
┌──────────────────────────────────────────────────────────────────┐
│                    CONVEX DATABASE (Cloud)                       │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│ TABLE: users                                                     │
│ ├── _id: Id<"users">                                            │
│ ├── email: string                                               │
│ ├── name: string                                                │
│ ├── clerkUserId: string (from Clerk auth)                      │
│ ├── workspaceId: Id<"workspaces">                              │
│ ├── role: "user" | "admin" | "owner"                           │
│ ├── createdAt: number (timestamp)                               │
│ └── isActive: boolean                                            │
│                                                                  │
│ TABLE: documents                                                 │
│ ├── _id: Id<"documents">                                        │
│ ├── filename: string                                            │
│ ├── fileType: "pdf" | "image" | "audio" | "video" | "web"     │
│ ├── storageId: string (reference to blob storage)              │
│ ├── status: "uploading" | "processing" | "completed" | "failed"│
│ ├── userId: Id<"users">                                        │
│ ├── uploadedAt: number                                          │
│ ├── processedAt: number?                                        │
│ ├── metadata: {                                                  │
│ │   size: number (bytes)                                        │
│ │   pageCount: number? (for PDFs)                              │
│ │   duration: number? (for audio/video)                        │
│ │ }                                                              │
│ └── error: string? (if failed)                                 │
│                                                                  │
│ TABLE: chunks                                                    │
│ ├── _id: Id<"chunks">                                          │
│ ├── documentId: Id<"documents">                                │
│ ├── content: string (1000 tokens)                              │
│ ├── chunkIndex: number                                          │
│ ├── pageNumber: number? (PDF)                                   │
│ ├── timestampStart: number? (Audio/Video)                      │
│ ├── timestampEnd: number? (Audio/Video)                        │
│ ├── neo4jId: string (reference to Neo4j)                       │
│ └── embedding: NOT STORED HERE (in Neo4j)                      │
│                                                                  │
│ TABLE: entities                                                  │
│ ├── _id: Id<"entities">                                        │
│ ├── name: string (e.g., "Albert Einstein")                    │
│ ├── entityType: string (PERSON, ORG, DATE, LOC, etc.)        │
│ ├── documentId: Id<"documents">                                │
│ ├── chunkIds: Id<"chunks">[] (mentions)                        │
│ ├── metadata: {                                                  │
│ │   description: string?                                        │
│ │   confidence: number (0-1)                                    │
│ │   aliases: string[]                                           │
│ │ }                                                              │
│ └── neo4jId: string (reference to Neo4j)                       │
│                                                                  │
│ TABLE: queries                                                   │
│ ├── _id: Id<"queries">                                         │
│ ├── userId: Id<"users">                                        │
│ ├── question: string                                            │
│ ├── answer: string? (after completion)                         │
│ ├── status: "pending" | "processing" | "completed" | "failed" │
│ ├── createdAt: number                                           │
│ ├── completedAt: number?                                        │
│ └── metadata: {                                                  │
│     retrievalMethod: "vector" | "graph" | "hybrid" | "web"    │
│     chunksUsed: number                                          │
│     processingTime: number (seconds)                           │
│     model: string                                               │
│   }                                                              │
│                                                                  │
│ TABLE: citations                                                 │
│ ├── _id: Id<"citations">                                       │
│ ├── queryId: string                                             │
│ ├── sourceType: string ("pdf", "audio", "video", etc.)        │
│ ├── sourceFile: string (filename)                              │
│ ├── documentId: Id<"documents">?                               │
│ ├── chunkId: Id<"chunks">?                                     │
│ ├── pageNumber: number? (PDF)                                   │
│ ├── timestampStart: number? (Audio/Video)                      │
│ ├── snippet: string (quoted text)                              │
│ └── relevanceScore: number (0-1)                               │
│                                                                  │
│ TABLE: notifications                                             │
│ ├── _id: Id<"notifications">                                   │
│ ├── userId: Id<"users">                                        │
│ ├── type: string                                                │
│ ├── title: string                                               │
│ ├── message: string                                             │
│ ├── isRead: boolean                                             │
│ ├── createdAt: number                                           │
│ └── readAt: number?                                             │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────┐
│                   NEO4J GRAPH DATABASE (Local)                   │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│ NODES:                                                           │
│                                                                  │
│ (:SourceDocument)                                               │
│ ├── id: String                                                  │
│ ├── filename: String                                            │
│ ├── fileType: String                                            │
│ ├── convexDocId: String (reference back)                       │
│ └── uploadedAt: Integer                                         │
│                                                                  │
│ (:ContentChunk)                                                 │
│ ├── id: String (UUID)                                          │
│ ├── content: String (text of chunk)                            │
│ ├── embedding: [Float] (384-dim vector)                        │
│ ├── chunkIndex: Integer                                         │
│ ├── pageNumber: Integer?                                        │
│ ├── convexChunkId: String (reference)                          │
│ └── createdAt: Integer                                          │
│                                                                  │
│ (:Entity)                                                        │
│ ├── id: String (UUID)                                          │
│ ├── name: String                                                │
│ ├── entityType: String (PERSON, ORG, etc.)                    │
│ ├── metadata: {properties map}                                  │
│ └── convexEntityId: String (reference)                         │
│                                                                  │
│ RELATIONSHIPS:                                                   │
│                                                                  │
│ (SourceDocument)-[:HAS_CHUNK {count: 150}]->(ContentChunk)    │
│ (ContentChunk)-[:MENTIONS {count: 2}]->(Entity)               │
│ (Entity)-[:RELATED_TO {weight: 0.85}]->(Entity)               │
│ (ContentChunk)-[:NEXT]->(ContentChunk)                        │
│ (ContentChunk)-[:SIMILAR_TO {score: 0.92}]->(ContentChunk)   │
│                                                                  │
│ INDICES:                                                         │
│                                                                  │
│ • chunk_embeddings (vector index for similarity search)         │
│ • entity_name (btree for entity search)                        │
│ • document_id (btree for document lookup)                      │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

---

## 5. API Communication Flows

```
┌─────────────────────────────────────────────────────────────────┐
│ FRONTEND → CONVEX (WebSocket Real-time)                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│ Import { useQuery } from "convex/react"                        │
│ const docs = useQuery(api.documents.getWorkspaceDocuments)    │
│                                                                 │
│ ↓ Automatically:                                               │
│ 1. WebSocket connection established                            │
│ 2. Query executed                                              │
│ 3. Real-time subscription set up                              │
│ 4. Data updates automatically when changed                    │
│ 5. No polling needed!                                          │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ CONVEX → AI SERVICE (HTTP REST)                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│ Convex Action:                                                  │
│   export const triggerProcessing = action({                    │
│     handler: async (ctx, args) => {                            │
│       const response = await fetch(                            │
│         "http://localhost:8000/api/process",                  │
│         {                                                       │
│           method: "POST",                                      │
│           body: JSON.stringify({...})                         │
│         }                                                       │
│       )                                                         │
│     }                                                           │
│   })                                                            │
│                                                                 │
│ Request Format:                                                 │
│   POST http://localhost:8000/api/process                      │
│   Content-Type: application/json                              │
│   {                                                             │
│     "documentId": "convex_id",                                │
│     "jobId": "job_id",                                        │
│     "fileUrl": "https://convex.../file.pdf",                │
│     "filename": "document.pdf",                               │
│     "fileType": "pdf",                                        │
│     "processingType": "full"                                  │
│   }                                                             │
│                                                                 │
│ Response:                                                        │
│   HTTP 200 OK                                                   │
│   {                                                             │
│     "success": true,                                           │
│     "documentId": "convex_id",                                │
│     "jobId": "job_id",                                        │
│     "message": "Processing started"                           │
│   }                                                             │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ AI SERVICE → CONVEX (HTTP Webhook Callback)                    │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│ After processing completes:                                    │
│   POST https://your-project.convex.cloud/webhook/...         │
│   {                                                             │
│     "documentId": "convex_id",                                │
│     "status": "completed",                                    │
│     "chunks": [                                                │
│       {                                                         │
│         "documentId": "convex_id",                            │
│         "content": "Chunk text...",                           │
│         "chunkIndex": 0,                                      │
│         "neo4jId": "neo4j_uuid"                              │
│       }                                                         │
│       // ... more chunks                                       │
│     ],                                                          │
│     "entities": [                                              │
│       {                                                         │
│         "name": "Albert Einstein",                            │
│         "entityType": "PERSON",                               │
│         "documentId": "convex_id",                            │
│         "chunkIds": ["chunk_id_1", "chunk_id_2"],            │
│         "metadata": {...},                                     │
│         "neo4jId": "neo4j_entity_uuid"                       │
│       }                                                         │
│       // ... more entities                                     │
│     ]                                                           │
│   }                                                             │
│                                                                 │
│ Convex receives → Updates database → Broadcasts to frontend   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ AI SERVICE ↔ NEO4J (Bolt Protocol)                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│ Connection:                                                      │
│   driver = GraphDatabase.driver(                               │
│     "bolt://localhost:7687",                                   │
│     auth=("neo4j", "password")                                │
│   )                                                             │
│                                                                 │
│ Write (Create Chunk with Embedding):                           │
│   CREATE (c:ContentChunk {                                     │
│     id: "uuid",                                                │
│     content: "text",                                            │
│     embedding: [0.1, 0.2, ..., 0.384],  ← 384-dim vector     │
│     chunkIndex: 0                                              │
│   })                                                             │
│                                                                 │
│ Read (Vector Search):                                          │
│   CALL db.index.vector.queryNodes(                            │
│     'chunk_embeddings',                                        │
│     5,                                                          │
│     [0.1, 0.2, ..., 0.384]  ← Query vector                   │
│   ) YIELD node, score                                         │
│   RETURN node, score ORDER BY score DESC                      │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ AI SERVICE ↔ OLLAMA (HTTP REST)                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│ Generate Response:                                             │
│   POST http://localhost:11434/api/generate                    │
│   {                                                             │
│     "model": "llama3",                                         │
│     "prompt": "Question + context...",                        │
│     "stream": false                                            │
│   }                                                             │
│                                                                 │
│ Response:                                                        │
│   {                                                             │
│     "response": "Answer text here..."                         │
│   }                                                             │
│                                                                 │
│ Extract Entities:                                              │
│   POST http://localhost:11434/api/chat                        │
│   {                                                             │
│     "model": "llama3",                                         │
│     "messages": [                                              │
│       {                                                         │
│         "role": "user",                                        │
│         "content": "Extract entities from: ..."               │
│       }                                                         │
│     ]                                                           │
│   }                                                             │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 6. Technology Stack Summary

```
┌─────────────────────────────────────────────────────────────────┐
│ FRONTEND (Port 5173)                                            │
├─────────────────────────────────────────────────────────────────┤
│ Framework:    React 18+                                         │
│ Build Tool:   Vite                                              │
│ Package Mgr:  Bun / NPM                                         │
│ Styling:      Tailwind CSS / Shadcn UI                         │
│ State:        Convex React hooks                               │
│ Auth:         Clerk (optional)                                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ CONVEX BACKEND (Cloud)                                          │
├─────────────────────────────────────────────────────────────────┤
│ Framework:    Convex                                            │
│ Language:     TypeScript                                        │
│ Database:     Convex Database (MongoDB-like)                   │
│ Storage:      Convex Blob Storage                              │
│ Deployment:   Convex Cloud                                     │
│ Functions:    Queries, Mutations, Actions, Webhooks           │
│ Auth:         Convex Auth or Clerk                             │
│ Real-time:    Built-in WebSocket                              │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ AI SERVICE (Port 8000)                                          │
├─────────────────────────────────────────────────────────────────┤
│ Framework:    FastAPI                                           │
│ Language:     Python 3.11+                                      │
│ Package Mgr:  pip / uv                                          │
│ Server:       Uvicorn                                           │
│ Async:        asyncio + httpx                                   │
│ Deployment:   Docker / AWS / GCP / Railway                     │
│                                                                 │
│ Libraries:                                                      │
│ • PyMuPDF - PDF parsing                                        │
│ • Camelot - Table extraction                                   │
│ • Tesseract - OCR                                              │
│ • Whisper - Audio transcription                                │
│ • BeautifulSoup - Web scraping                                 │
│ • sentence-transformers - Embeddings                           │
│ • neo4j - Graph DB driver                                      │
│ • ollama - LLM client                                          │
│ • httpx - Async HTTP                                           │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ NEO4J GRAPH DATABASE (Port 7687/7474)                           │
├─────────────────────────────────────────────────────────────────┤
│ Version:      5.15+                                             │
│ Protocol:     Bolt (7687)                                       │
│ Web UI:       Browser (7474)                                    │
│ Language:     Cypher (query language)                          │
│ Plugins:      APOC, GDS                                         │
│ Vector Index: Built-in (similarity search)                     │
│ Deployment:   Docker / Neo4j Aura / Self-hosted               │
│ Auth:         neo4j / password                                  │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ OLLAMA LLM SERVICE (Port 11434)                                 │
├─────────────────────────────────────────────────────────────────┤
│ Models:       llama3, mistral, neural-chat, etc.               │
│ Size:         4GB - 70GB (depending on model)                   │
│ Memory:       Needs 8GB+ RAM                                    │
│ GPU:          Optional (NVIDIA CUDA recommended)               │
│ API:          REST (HTTP)                                       │
│ Deployment:   Docker / Local installation / Ollama cloud      │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ EXTERNAL SERVICES (Optional)                                    │
├─────────────────────────────────────────────────────────────────┤
│ Tavily API:   Web search (question answering)                  │
│ Clerk:        Authentication (optional)                        │
│ AWS/GCP:      Deployment, storage                              │
│ Vercel/etc:   Frontend deployment                              │
└─────────────────────────────────────────────────────────────────┘
```

---

These diagrams show:
1. **Overall System Architecture** - How all components connect
2. **Document Processing** - Step-by-step flow from upload to completion
3. **Query Processing** - How questions are answered
4. **Data Models** - What data is stored where
5. **API Communication** - How components talk to each other
6. **Technology Stack** - What tech each component uses

Reference these when building, integrating, or troubleshooting!
