# SAGE Python AI Service - Backend Development Guide

> **Complete specification for Python backend team**

## 📋 Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [API Contract & Endpoints](#api-contract--endpoints)
3. [Data Models & Schemas](#data-models--schemas)
4. [Integration Points](#integration-points)
5. [File Processing Pipeline](#file-processing-pipeline)
6. [Neo4j Integration](#neo4j-integration)
7. [Error Handling & Retries](#error-handling--retries)
8. [Project Structure](#project-structure)
9. [Testing Strategy](#testing-strategy)
10. [Deployment Guide](#deployment-guide)

---

## 🏗️ Architecture Overview

### System Context

```
┌─────────────────────────────────────────────────────────────────┐
│                         CONVEX BACKEND                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │  Frontend    │→ │   Mutations  │→ │   Actions (calls →)  │  │
│  │  (React)     │  │   Queries    │  │   Python AI Service  │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
│                            ↓                      ↓              │
│                    ┌──────────────┐      ┌──────────────┐       │
│                    │  Convex DB   │      │ File Storage │       │
│                    │  (metadata)  │      │   (files)    │       │
│                    └──────────────┘      └──────────────┘       │
└─────────────────────────────────────────────────────────────────┘
                                ↓ HTTP Actions (calls)
                                ↓ Webhooks (callbacks)
┌─────────────────────────────────────────────────────────────────┐
│                     PYTHON AI SERVICE (YOU!)                    │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌──────────┐  │
│  │  FastAPI   │→ │  Parsers   │→ │ Embeddings │→ │   Neo4j  │  │
│  │  Endpoints │  │ (PDF/etc)  │  │  (vectors) │  │   Graph  │  │
│  └────────────┘  └────────────┘  └────────────┘  └──────────┘  │
│         ↓                                              ↓         │
│  ┌────────────┐  ┌────────────┐  ┌────────────────────────┐    │
│  │   Ollama   │  │  Chunking  │  │    Entity Extraction   │    │
│  │    LLM     │  │  Service   │  │   (LLM-based NER)      │    │
│  └────────────┘  └────────────┘  └────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

### Your Responsibilities

The Python AI Service is responsible for:

1. **File Processing** - Parse PDFs, images, audio, video, web pages
2. **Text Chunking** - Split content into semantic chunks
3. **Embeddings** - Generate vector embeddings for chunks
4. **Entity Extraction** - Extract entities using LLM (PERSON, ORG, DATE, etc.)
5. **Knowledge Graph** - Build and maintain Neo4j graph
6. **Query Processing** - Vector + graph-based retrieval
7. **Answer Generation** - Synthesize answers with citations
8. **Webhook Callbacks** - Report results back to Convex

### What You DON'T Handle

- ❌ User authentication (handled by Convex/Clerk)
- ❌ File storage (handled by Convex Storage)
- ❌ Metadata storage (handled by Convex DB)
- ❌ Real-time updates (handled by Convex)
- ❌ Quota management (handled by Convex)
- ❌ Frontend concerns (handled by React)

---

## 🔌 API Contract & Endpoints

### Base URL

```
http://localhost:8000  # Development
https://your-ai-service.com  # Production
```

### Required Endpoints

#### 1. Health Check

```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": 1705843200,
  "services": {
    "ollama": "connected",
    "neo4j": "connected",
    "embeddings": "loaded"
  },
  "version": "1.0.0"
}
```

**Purpose:** Convex checks this to verify AI service is running

---

#### 2. Process Document

```http
POST /api/process
Content-Type: application/json
```

**Request Body:**
```json
{
  "documentId": "convex_doc_id_123",
  "jobId": "convex_job_id_456",
  "fileUrl": "https://convex-storage.com/files/abc123",
  "filename": "research-paper.pdf",
  "fileType": "pdf",  // "pdf" | "image" | "audio" | "video" | "web" | "youtube"
  "processingType": "full"  // "full" | "parsing" | "embedding" | "entities"
}
```

**Your Tasks:**

1. **Download file** from `fileUrl`
2. **Parse** based on `fileType`:
   - PDF: Extract text, tables, images (PyMuPDF + Camelot)
   - Image: OCR with Tesseract
   - Audio/Video: Transcribe with Whisper
   - Web: Scrape with BeautifulSoup
   - YouTube: Download + transcribe with yt-dlp + Whisper
3. **Chunk** the extracted text
4. **Generate embeddings** for each chunk
5. **Extract entities** using Ollama LLM
6. **Store in Neo4j**:
   - Create Document node
   - Create Chunk nodes with embeddings
   - Create Entity nodes
   - Create relationships
7. **Send results to Convex webhook**

**Response:**
```json
{
  "success": true,
  "documentId": "convex_doc_id_123",
  "jobId": "convex_job_id_456",
  "message": "Processing started",
  "estimatedTime": 120  // seconds
}
```

**Webhook Callback (when done):**

```http
POST https://your-deployment.convex.site/webhook/processing-complete
Content-Type: application/json
```

**Callback Body:**
```json
{
  "documentId": "convex_doc_id_123",
  "status": "completed",  // "completed" | "failed"
  "chunks": [
    {
      "documentId": "convex_doc_id_123",
      "content": "This is chunk text...",
      "chunkIndex": 0,
      "pageNumber": 1,  // optional, for PDFs
      "timestampStart": 0.0,  // optional, for audio/video
      "timestampEnd": 5.2,
      "neo4jId": "neo4j_chunk_uuid"
    }
    // ... more chunks
  ],
  "entities": [
    {
      "name": "Albert Einstein",
      "entityType": "PERSON",
      "documentId": "convex_doc_id_123",
      "chunkIds": ["convex_chunk_1", "convex_chunk_2"],
      "metadata": {
        "description": "Physicist",
        "confidence": 0.95,
        "aliases": ["Einstein", "A. Einstein"]
      },
      "neo4jId": "neo4j_entity_uuid"
    }
    // ... more entities
  ],
  "error": null  // or error message if failed
}
```

---

#### 3. Query AI

```http
POST /api/query
Content-Type: application/json
```

**Request Body:**
```json
{
  "queryId": "convex_query_id_789",
  "question": "What is quantum entanglement?",
  "documentIds": ["doc1", "doc2"]  // optional: limit to specific documents
}
```

**Your Tasks:**

1. **Generate query embedding**
2. **Vector search** in Neo4j (find relevant chunks)
3. **Graph traversal** (find related entities and context)
4. **Web search** (optional: use Tavily for recent info)
5. **Synthesize answer** using Ollama LLM with context
6. **Generate citations** with precise source locations
7. **Send results to Convex**

**Response:**
```json
{
  "success": true,
  "queryId": "convex_query_id_789",
  "answer": "Quantum entanglement is a phenomenon where particles become correlated... [1][2]",
  "citations": [
    {
      "queryId": "convex_query_id_789",
      "sourceType": "pdf",
      "sourceFile": "quantum-physics.pdf",
      "documentId": "convex_doc_id_123",
      "chunkId": "convex_chunk_5",
      "pageNumber": 42,
      "snippet": "...particles become correlated...",
      "relevanceScore": 0.92
    }
    // ... more citations
  ],
  "metadata": {
    "retrievalMethod": "hybrid",  // "vector" | "graph" | "hybrid" | "web"
    "chunksUsed": 5,
    "processingTime": 2.3,  // seconds
    "model": "llama3:70b"
  }
}
```

**Note:** Update Convex via mutation call, not webhook for this one.

---

#### 4. Extract Entities

```http
POST /api/extract-entities
Content-Type: application/json
```

**Request Body:**
```json
{
  "documentId": "convex_doc_id_123",
  "chunks": [
    {
      "id": "convex_chunk_1",
      "content": "Albert Einstein developed the theory of relativity..."
    }
    // ... more chunks
  ]
}
```

**Response:**
```json
{
  "success": true,
  "entities": [
    {
      "name": "Albert Einstein",
      "entityType": "PERSON",
      "documentId": "convex_doc_id_123",
      "chunkIds": ["convex_chunk_1"],
      "metadata": {
        "description": "Physicist",
        "confidence": 0.95
      }
    }
    // ... more entities
  ]
}
```

---

#### 5. Build Knowledge Graph

```http
POST /api/build-graph
Content-Type: application/json
```

**Request Body:**
```json
{
  "documentId": "convex_doc_id_123",
  "jobId": "convex_job_id_456"
}
```

**Your Tasks:**

1. Get chunks from Neo4j for this document
2. Extract relationships using LLM
3. Create graph structure:
   - `(Document)-[:HAS_CHUNK]->(Chunk)`
   - `(Chunk)-[:MENTIONS]->(Entity)`
   - `(Entity)-[:RELATED_TO]->(Entity)`
4. Store in Neo4j
5. Send graph nodes/edges to Convex for visualization

**Response:**
```json
{
  "success": true,
  "nodeCount": 145,
  "relationshipCount": 287,
  "graphData": {
    "nodes": [
      {
        "nodeId": "neo4j_uuid_1",
        "nodeType": "entity",
        "label": "Albert Einstein",
        "properties": { "type": "PERSON" }
      }
    ],
    "edges": [
      {
        "edgeId": "neo4j_rel_1",
        "sourceNodeId": "neo4j_uuid_1",
        "targetNodeId": "neo4j_uuid_2",
        "relationshipType": "RELATED_TO",
        "weight": 0.8
      }
    ]
  }
}
```

---

#### 6. Job Status Updates (Progressive)

```http
POST https://your-deployment.convex.site/webhook/job-status
Content-Type: application/json
```

**Send this during long-running jobs:**

```json
{
  "jobId": "convex_job_id_456",
  "status": "running",  // "pending" | "running" | "completed" | "failed"
  "progress": 45,  // 0-100
  "error": null,
  "result": null
}
```

**When to send:**
- Every 10-20% progress during processing
- On completion
- On failure

---

## 📊 Data Models & Schemas

### Pydantic Models (Expected)

```python
# models.py
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum

class FileType(str, Enum):
    PDF = "pdf"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    WEB = "web"
    YOUTUBE = "youtube"

class ProcessingType(str, Enum):
    FULL = "full"
    PARSING = "parsing"
    EMBEDDING = "embedding"
    ENTITIES = "entities"

class ProcessDocumentRequest(BaseModel):
    documentId: str
    jobId: str
    fileUrl: str
    filename: str
    fileType: FileType
    processingType: ProcessingType = ProcessingType.FULL

class ChunkData(BaseModel):
    documentId: str
    content: str
    chunkIndex: int
    pageNumber: Optional[int] = None
    timestampStart: Optional[float] = None
    timestampEnd: Optional[float] = None
    boundingBox: Optional[Dict[str, float]] = None
    neo4jId: Optional[str] = None

class EntityMetadata(BaseModel):
    description: Optional[str] = None
    confidence: Optional[float] = None
    aliases: Optional[List[str]] = None

class EntityData(BaseModel):
    name: str
    entityType: str  # PERSON, ORG, DATE, LOCATION, etc.
    documentId: str
    chunkIds: List[str]
    metadata: Optional[EntityMetadata] = None
    neo4jId: Optional[str] = None

class ProcessingComplete(BaseModel):
    documentId: str
    status: str  # "completed" | "failed"
    chunks: List[ChunkData]
    entities: List[EntityData]
    error: Optional[str] = None

class QueryRequest(BaseModel):
    queryId: str
    question: str
    documentIds: Optional[List[str]] = None

class Citation(BaseModel):
    queryId: str
    sourceType: str
    sourceFile: str
    documentId: Optional[str] = None
    chunkId: Optional[str] = None
    pageNumber: Optional[int] = None
    timestampStart: Optional[float] = None
    timestampEnd: Optional[float] = None
    url: Optional[str] = None
    snippet: str
    relevanceScore: Optional[float] = None

class QueryMetadata(BaseModel):
    retrievalMethod: str
    chunksUsed: int
    processingTime: float
    model: str

class QueryResponse(BaseModel):
    success: bool
    queryId: str
    answer: str
    citations: List[Citation]
    metadata: QueryMetadata
```

---

## 🔗 Integration Points

### 1. Convex Integration

**HTTP Client Setup:**

```python
# config/convex_client.py
import httpx
from typing import Dict, Any

class ConvexClient:
    def __init__(self, convex_url: str):
        self.base_url = convex_url
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def send_processing_complete(
        self, 
        document_id: str,
        status: str,
        chunks: List[Dict],
        entities: List[Dict],
        error: Optional[str] = None
    ):
        """Send processing results to Convex webhook"""
        webhook_url = f"{self.base_url}/webhook/processing-complete"
        
        payload = {
            "documentId": document_id,
            "status": status,
            "chunks": chunks,
            "entities": entities,
            "error": error
        }
        
        response = await self.client.post(webhook_url, json=payload)
        response.raise_for_status()
        return response.json()
    
    async def update_job_status(
        self,
        job_id: str,
        status: str,
        progress: int,
        error: Optional[str] = None
    ):
        """Update job progress in Convex"""
        webhook_url = f"{self.base_url}/webhook/job-status"
        
        payload = {
            "jobId": job_id,
            "status": status,
            "progress": progress,
            "error": error
        }
        
        response = await self.client.post(webhook_url, json=payload)
        response.raise_for_status()
        return response.json()
    
    async def download_file(self, file_url: str) -> bytes:
        """Download file from Convex storage"""
        response = await self.client.get(file_url)
        response.raise_for_status()
        return response.content
```

---

### 2. Neo4j Integration

**Expected Graph Schema:**

```cypher
// Node Types
(:SourceDocument {
  id: String,              // Convex document ID
  filename: String,
  fileType: String,
  uploadedAt: Integer,
  metadata: Map
})

(:ContentChunk {
  id: String,              // Unique ID (UUID)
  convexChunkId: String,   // Reference to Convex
  content: String,
  embedding: [Float],      // 384-dim vector
  chunkIndex: Integer,
  pageNumber: Integer?,
  timestampStart: Float?,
  timestampEnd: Float?
})

(:Entity {
  id: String,              // Unique ID (UUID)
  convexEntityId: String,  // Reference to Convex
  name: String,
  entityType: String,
  metadata: Map
})

// Relationship Types
(:SourceDocument)-[:HAS_CHUNK]->(:ContentChunk)
(:ContentChunk)-[:MENTIONS]->(:Entity)
(:Entity)-[:RELATED_TO {weight: Float}]->(:Entity)
(:ContentChunk)-[:NEXT]->(:ContentChunk)  // Sequential chunks
(:ContentChunk)-[:SIMILAR_TO {score: Float}]->(:ContentChunk)
```

**Neo4j Client:**

```python
# knowledge_graph/neo4j_client.py
from neo4j import AsyncGraphDatabase
from typing import List, Dict, Any, Optional

class Neo4jClient:
    def __init__(self, uri: str, user: str, password: str):
        self.driver = AsyncGraphDatabase.driver(uri, auth=(user, password))
    
    async def create_document_node(
        self, 
        document_id: str, 
        filename: str, 
        file_type: str,
        metadata: Dict
    ) -> str:
        """Create document node in Neo4j"""
        async with self.driver.session() as session:
            result = await session.run(
                """
                CREATE (d:SourceDocument {
                    id: $documentId,
                    filename: $filename,
                    fileType: $fileType,
                    uploadedAt: timestamp(),
                    metadata: $metadata
                })
                RETURN d.id as id
                """,
                documentId=document_id,
                filename=filename,
                fileType=file_type,
                metadata=metadata
            )
            record = await result.single()
            return record["id"]
    
    async def create_chunk_with_embedding(
        self,
        chunk_id: str,
        convex_chunk_id: str,
        document_id: str,
        content: str,
        embedding: List[float],
        chunk_index: int,
        page_number: Optional[int] = None
    ) -> str:
        """Create chunk node with vector embedding"""
        async with self.driver.session() as session:
            result = await session.run(
                """
                MATCH (d:SourceDocument {id: $documentId})
                CREATE (c:ContentChunk {
                    id: $chunkId,
                    convexChunkId: $convexChunkId,
                    content: $content,
                    embedding: $embedding,
                    chunkIndex: $chunkIndex,
                    pageNumber: $pageNumber
                })
                CREATE (d)-[:HAS_CHUNK]->(c)
                RETURN c.id as id
                """,
                chunkId=chunk_id,
                convexChunkId=convex_chunk_id,
                documentId=document_id,
                content=content,
                embedding=embedding,
                chunkIndex=chunk_index,
                pageNumber=page_number
            )
            record = await result.single()
            return record["id"]
    
    async def vector_search(
        self,
        query_embedding: List[float],
        limit: int = 10,
        document_ids: Optional[List[str]] = None
    ) -> List[Dict]:
        """Search for similar chunks using vector similarity"""
        async with self.driver.session() as session:
            # Use Neo4j vector index
            query = """
            CALL db.index.vector.queryNodes(
                'chunk_embeddings', 
                $limit, 
                $embedding
            ) YIELD node, score
            """
            
            if document_ids:
                query += """
                MATCH (d:SourceDocument)-[:HAS_CHUNK]->(node)
                WHERE d.id IN $documentIds
                """
            
            query += """
            RETURN node.id as id,
                   node.content as content,
                   node.convexChunkId as convexChunkId,
                   score
            ORDER BY score DESC
            """
            
            result = await session.run(
                query,
                embedding=query_embedding,
                limit=limit,
                documentIds=document_ids
            )
            
            return [record.data() async for record in result]
    
    async def get_chunk_context(
        self,
        chunk_id: str,
        context_size: int = 2
    ) -> List[Dict]:
        """Get surrounding chunks for context"""
        async with self.driver.session() as session:
            result = await session.run(
                """
                MATCH (c:ContentChunk {id: $chunkId})
                MATCH (d:SourceDocument)-[:HAS_CHUNK]->(neighbor:ContentChunk)
                WHERE neighbor.chunkIndex >= c.chunkIndex - $contextSize
                  AND neighbor.chunkIndex <= c.chunkIndex + $contextSize
                RETURN neighbor.id as id,
                       neighbor.content as content,
                       neighbor.chunkIndex as chunkIndex
                ORDER BY neighbor.chunkIndex
                """,
                chunkId=chunk_id,
                contextSize=context_size
            )
            
            return [record.data() async for record in result]
    
    async def create_entity(
        self,
        entity_id: str,
        convex_entity_id: str,
        name: str,
        entity_type: str,
        metadata: Dict
    ) -> str:
        """Create entity node"""
        async with self.driver.session() as session:
            result = await session.run(
                """
                CREATE (e:Entity {
                    id: $entityId,
                    convexEntityId: $convexEntityId,
                    name: $name,
                    entityType: $entityType,
                    metadata: $metadata
                })
                RETURN e.id as id
                """,
                entityId=entity_id,
                convexEntityId=convex_entity_id,
                name=name,
                entityType=entity_type,
                metadata=metadata
            )
            record = await result.single()
            return record["id"]
    
    async def link_chunk_to_entity(
        self,
        chunk_id: str,
        entity_id: str
    ):
        """Create MENTIONS relationship"""
        async with self.driver.session() as session:
            await session.run(
                """
                MATCH (c:ContentChunk {id: $chunkId})
                MATCH (e:Entity {id: $entityId})
                MERGE (c)-[:MENTIONS]->(e)
                """,
                chunkId=chunk_id,
                entityId=entity_id
            )
    
    async def get_related_entities(
        self,
        entity_id: str,
        max_depth: int = 2
    ) -> List[Dict]:
        """Get related entities via graph traversal"""
        async with self.driver.session() as session:
            result = await session.run(
                """
                MATCH (e:Entity {id: $entityId})-[r:RELATED_TO*1..$maxDepth]-(related:Entity)
                RETURN DISTINCT related.id as id,
                       related.name as name,
                       related.entityType as entityType
                """,
                entityId=entity_id,
                maxDepth=max_depth
            )
            
            return [record.data() async for record in result]
```

---

## 🔄 File Processing Pipeline

### Expected Flow

```python
# ingestion/orchestrator.py
from typing import Dict, Any
import logging
from pathlib import Path

class DocumentOrchestrator:
    def __init__(
        self,
        convex_client,
        neo4j_client,
        embedding_service,
        llm_client
    ):
        self.convex = convex_client
        self.neo4j = neo4j_client
        self.embeddings = embedding_service
        self.llm = llm_client
        self.logger = logging.getLogger(__name__)
    
    async def process_document(
        self,
        document_id: str,
        job_id: str,
        file_url: str,
        filename: str,
        file_type: str,
        processing_type: str = "full"
    ) -> Dict[str, Any]:
        """Main orchestration logic"""
        
        try:
            # Step 1: Download file
            self.logger.info(f"Downloading {filename}...")
            await self.convex.update_job_status(job_id, "running", 5)
            
            file_content = await self.convex.download_file(file_url)
            temp_path = Path(f"/tmp/{filename}")
            temp_path.write_bytes(file_content)
            
            # Step 2: Parse content
            self.logger.info(f"Parsing {file_type} file...")
            await self.convex.update_job_status(job_id, "running", 15)
            
            parser = self._get_parser(file_type)
            parsed_content = await parser.parse(temp_path)
            
            # Step 3: Chunk text
            self.logger.info("Chunking text...")
            await self.convex.update_job_status(job_id, "running", 30)
            
            chunks = await self._chunk_content(
                parsed_content,
                document_id
            )
            
            # Step 4: Generate embeddings
            self.logger.info("Generating embeddings...")
            await self.convex.update_job_status(job_id, "running", 50)
            
            for chunk in chunks:
                embedding = await self.embeddings.generate(chunk["content"])
                chunk["embedding"] = embedding
            
            # Step 5: Store in Neo4j
            self.logger.info("Storing in Neo4j...")
            await self.convex.update_job_status(job_id, "running", 65)
            
            await self.neo4j.create_document_node(
                document_id,
                filename,
                file_type,
                {"source": "upload"}
            )
            
            chunk_data_for_convex = []
            for chunk in chunks:
                neo4j_id = await self.neo4j.create_chunk_with_embedding(
                    chunk_id=chunk["id"],
                    convex_chunk_id="",  # Will be set by Convex
                    document_id=document_id,
                    content=chunk["content"],
                    embedding=chunk["embedding"],
                    chunk_index=chunk["index"],
                    page_number=chunk.get("pageNumber")
                )
                
                chunk_data_for_convex.append({
                    "documentId": document_id,
                    "content": chunk["content"],
                    "chunkIndex": chunk["index"],
                    "pageNumber": chunk.get("pageNumber"),
                    "timestampStart": chunk.get("timestampStart"),
                    "timestampEnd": chunk.get("timestampEnd"),
                    "neo4jId": neo4j_id
                })
            
            # Step 6: Extract entities
            self.logger.info("Extracting entities...")
            await self.convex.update_job_status(job_id, "running", 80)
            
            entities = await self._extract_entities(
                chunks,
                document_id
            )
            
            entity_data_for_convex = []
            for entity in entities:
                neo4j_id = await self.neo4j.create_entity(
                    entity_id=entity["id"],
                    convex_entity_id="",  # Will be set by Convex
                    name=entity["name"],
                    entity_type=entity["type"],
                    metadata=entity.get("metadata", {})
                )
                
                # Link to chunks
                for chunk_id in entity["chunk_ids"]:
                    await self.neo4j.link_chunk_to_entity(
                        chunk_id,
                        entity["id"]
                    )
                
                entity_data_for_convex.append({
                    "name": entity["name"],
                    "entityType": entity["type"],
                    "documentId": document_id,
                    "chunkIds": [],  # Will be populated by Convex
                    "metadata": entity.get("metadata"),
                    "neo4jId": neo4j_id
                })
            
            # Step 7: Send results to Convex
            self.logger.info("Sending results to Convex...")
            await self.convex.update_job_status(job_id, "running", 95)
            
            await self.convex.send_processing_complete(
                document_id=document_id,
                status="completed",
                chunks=chunk_data_for_convex,
                entities=entity_data_for_convex,
                error=None
            )
            
            # Step 8: Complete
            await self.convex.update_job_status(job_id, "completed", 100)
            
            self.logger.info(f"Processing complete for {filename}")
            return {"success": True}
            
        except Exception as e:
            self.logger.error(f"Processing failed: {str(e)}")
            
            await self.convex.send_processing_complete(
                document_id=document_id,
                status="failed",
                chunks=[],
                entities=[],
                error=str(e)
            )
            
            await self.convex.update_job_status(
                job_id,
                "failed",
                0,
                error=str(e)
            )
            
            raise
    
    def _get_parser(self, file_type: str):
        """Get appropriate parser for file type"""
        from .connectors import (
            PDFParser,
            ImageParser,
            AudioParser,
            VideoParser,
            WebParser,
            YouTubeParser
        )
        
        parsers = {
            "pdf": PDFParser(),
            "image": ImageParser(),
            "audio": AudioParser(),
            "video": VideoParser(),
            "web": WebParser(),
            "youtube": YouTubeParser()
        }
        
        return parsers.get(file_type)
    
    async def _chunk_content(
        self,
        content: Dict,
        document_id: str
    ) -> List[Dict]:
        """Chunk the parsed content"""
        from .processing.chunking import SemanticChunker
        
        chunker = SemanticChunker(
            chunk_size=1000,
            chunk_overlap=200
        )
        
        return await chunker.chunk(content)
    
    async def _extract_entities(
        self,
        chunks: List[Dict],
        document_id: str
    ) -> List[Dict]:
        """Extract entities using LLM"""
        from .knowledge_graph.entity_extractor import EntityExtractor
        
        extractor = EntityExtractor(self.llm)
        return await extractor.extract(chunks, document_id)
```

---

### Parsers Interface

```python
# ingestion/connectors/base.py
from abc import ABC, abstractmethod
from typing import Dict, Any
from pathlib import Path

class BaseParser(ABC):
    @abstractmethod
    async def parse(self, file_path: Path) -> Dict[str, Any]:
        """
        Parse file and return structured content
        
        Returns:
            {
                "text": str,  # Main text content
                "metadata": {
                    "pageCount": int (optional),
                    "duration": float (optional),
                    ...
                },
                "sections": [  # Optional structured sections
                    {
                        "text": str,
                        "pageNumber": int (optional),
                        "timestamp": float (optional),
                        "boundingBox": dict (optional)
                    }
                ]
            }
        """
        pass
```

```python
# ingestion/connectors/pdf_parser.py
import pymupdf  # PyMuPDF
import camelot
from pathlib import Path
from typing import Dict, Any

class PDFParser(BaseParser):
    async def parse(self, file_path: Path) -> Dict[str, Any]:
        """Parse PDF with text, tables, and images"""
        
        # Extract text
        doc = pymupdf.open(file_path)
        sections = []
        
        for page_num, page in enumerate(doc, start=1):
            text = page.get_text()
            sections.append({
                "text": text,
                "pageNumber": page_num
            })
        
        # Extract tables
        tables = camelot.read_pdf(str(file_path), pages="all")
        table_texts = [table.df.to_string() for table in tables]
        
        full_text = "\n\n".join([s["text"] for s in sections])
        if table_texts:
            full_text += "\n\nTABLES:\n" + "\n\n".join(table_texts)
        
        return {
            "text": full_text,
            "metadata": {
                "pageCount": len(doc)
            },
            "sections": sections
        }
```

```python
# ingestion/connectors/audio_parser.py
import whisper
from pathlib import Path
from typing import Dict, Any

class AudioParser(BaseParser):
    def __init__(self):
        self.model = whisper.load_model("base")
    
    async def parse(self, file_path: Path) -> Dict[str, Any]:
        """Transcribe audio with timestamps"""
        
        result = self.model.transcribe(
            str(file_path),
            word_timestamps=True
        )
        
        sections = []
        for segment in result["segments"]:
            sections.append({
                "text": segment["text"],
                "timestampStart": segment["start"],
                "timestampEnd": segment["end"]
            })
        
        return {
            "text": result["text"],
            "metadata": {
                "duration": result.get("duration", 0)
            },
            "sections": sections
        }
```

---

## 🧠 LLM & Embeddings

### Ollama Client

```python
# generation/llm_client.py
import ollama
from typing import List, Dict, Optional

class OllamaClient:
    def __init__(self, host: str = "http://localhost:11434", model: str = "llama3"):
        self.host = host
        self.model = model
        ollama.Client(host=host)
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7
    ) -> str:
        """Generate text completion"""
        
        messages = []
        if system_prompt:
            messages.append({
                "role": "system",
                "content": system_prompt
            })
        
        messages.append({
            "role": "user",
            "content": prompt
        })
        
        response = ollama.chat(
            model=self.model,
            messages=messages,
            options={"temperature": temperature}
        )
        
        return response["message"]["content"]
    
    async def extract_entities(self, text: str) -> List[Dict]:
        """Extract named entities from text"""
        
        prompt = f"""
        Extract all named entities from the following text.
        For each entity, provide: name, type (PERSON, ORG, DATE, LOCATION, etc.), and a brief description.
        
        Text: {text}
        
        Return as JSON array:
        [
          {{"name": "...", "type": "...", "description": "..."}},
          ...
        ]
        """
        
        response = await self.generate(
            prompt,
            system_prompt="You are an expert at named entity recognition."
        )
        
        import json
        return json.loads(response)
    
    async def generate_answer_with_citations(
        self,
        question: str,
        context_chunks: List[Dict],
        web_context: Optional[str] = None
    ) -> Dict:
        """Generate answer with citation markers"""
        
        # Build context with citation markers
        context_parts = []
        for i, chunk in enumerate(context_chunks, start=1):
            context_parts.append(f"[{i}] {chunk['content']}")
        
        context = "\n\n".join(context_parts)
        
        if web_context:
            context += f"\n\n[WEB] {web_context}"
        
        prompt = f"""
        Answer the following question based on the provided context.
        Include citation numbers [1], [2], etc. in your answer to reference specific sources.
        
        Question: {question}
        
        Context:
        {context}
        
        Answer with citations:
        """
        
        answer = await self.generate(
            prompt,
            system_prompt="You are a helpful AI assistant that provides accurate answers with proper citations.",
            temperature=0.3
        )
        
        return {
            "answer": answer,
            "sources_used": len(context_chunks)
        }
```

### Embeddings Service

```python
# processing/embeddings.py
from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np

class EmbeddingService:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model = SentenceTransformer(model_name)
        self.dimension = 384  # For all-MiniLM-L6-v2
    
    async def generate(self, text: str) -> List[float]:
        """Generate embedding for text"""
        embedding = self.model.encode(text)
        return embedding.tolist()
    
    async def generate_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        embeddings = self.model.encode(texts, show_progress_bar=True)
        return embeddings.tolist()
    
    def cosine_similarity(
        self,
        embedding1: List[float],
        embedding2: List[float]
    ) -> float:
        """Calculate cosine similarity"""
        a = np.array(embedding1)
        b = np.array(embedding2)
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
```

---

## 🗂️ Project Structure

```
ai_service/
├── src/
│   ├── __init__.py
│   ├── main.py                    # FastAPI app entry
│   │
│   ├── config/
│   │   ├── __init__.py
│   │   ├── settings.py            # Pydantic settings
│   │   ├── convex_client.py       # Convex HTTP client
│   │   └── logging_config.py      # Logging setup
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── health.py          # GET /health
│   │   │   ├── process.py         # POST /api/process
│   │   │   ├── query.py           # POST /api/query
│   │   │   ├── entities.py        # POST /api/extract-entities
│   │   │   └── graph.py           # POST /api/build-graph
│   │   └── dependencies.py        # FastAPI dependencies
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── requests.py            # Request models
│   │   ├── responses.py           # Response models
│   │   └── domain.py              # Domain models
│   │
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── orchestrator.py        # Main processing orchestrator
│   │   └── connectors/
│   │       ├── __init__.py
│   │       ├── base.py            # Abstract base parser
│   │       ├── pdf_parser.py      # PyMuPDF + Camelot
│   │       ├── image_parser.py    # Tesseract OCR
│   │       ├── audio_parser.py    # Whisper
│   │       ├── video_parser.py    # MoviePy + Whisper
│   │       ├── web_parser.py      # BeautifulSoup
│   │       └── youtube_parser.py  # yt-dlp + Whisper
│   │
│   ├── processing/
│   │   ├── __init__.py
│   │   ├── chunking.py            # Text chunking service
│   │   └── embeddings.py          # Sentence-Transformers
│   │
│   ├── knowledge_graph/
│   │   ├── __init__.py
│   │   ├── neo4j_client.py        # Neo4j driver wrapper
│   │   ├── entity_extractor.py    # LLM-based NER
│   │   └── graph_builder.py       # Build KG from content
│   │
│   ├── retrieval/
│   │   ├── __init__.py
│   │   ├── vector_search.py       # Neo4j vector search
│   │   ├── graph_search.py        # Cypher-based traversal
│   │   ├── web_search.py          # Tavily integration
│   │   └── hybrid_retriever.py    # Combines methods
│   │
│   ├── generation/
│   │   ├── __init__.py
│   │   ├── llm_client.py          # Ollama client
│   │   ├── prompts.py             # Prompt templates
│   │   └── synthesizer.py         # Answer generation
│   │
│   └── utils/
│       ├── __init__.py
│       ├── file_utils.py          # File handling
│       ├── text_utils.py          # Text processing
│       └── retry.py               # Retry logic
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_parsers/
│   ├── test_processing/
│   ├── test_knowledge_graph/
│   └── test_retrieval/
│
├── scripts/
│   ├── setup_neo4j.py             # Initialize Neo4j schema
│   └── download_models.py         # Download ML models
│
├── .env.example
├── pyproject.toml
├── docker-compose.yml             # Neo4j + Ollama
└── README.md
```

---

## 🧪 Testing Strategy

### Unit Tests

```python
# tests/test_parsers/test_pdf_parser.py
import pytest
from pathlib import Path
from src.ingestion.connectors.pdf_parser import PDFParser

@pytest.mark.asyncio
async def test_pdf_parser():
    parser = PDFParser()
    test_file = Path("tests/fixtures/sample.pdf")
    
    result = await parser.parse(test_file)
    
    assert "text" in result
    assert "metadata" in result
    assert "pageCount" in result["metadata"]
    assert len(result["text"]) > 0
```

### Integration Tests

```python
# tests/test_integration/test_document_processing.py
import pytest
from src.ingestion.orchestrator import DocumentOrchestrator

@pytest.mark.asyncio
async def test_full_document_processing(
    orchestrator,
    mock_convex_client,
    mock_neo4j_client
):
    result = await orchestrator.process_document(
        document_id="test_doc_123",
        job_id="test_job_456",
        file_url="https://test.com/file.pdf",
        filename="test.pdf",
        file_type="pdf"
    )
    
    assert result["success"] is True
    assert mock_convex_client.send_processing_complete.called
    assert mock_neo4j_client.create_document_node.called
```

### End-to-End Tests

```python
# tests/test_e2e/test_api.py
import pytest
from httpx import AsyncClient
from src.main import app

@pytest.mark.asyncio
async def test_process_endpoint():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/process",
            json={
                "documentId": "test_123",
                "jobId": "job_456",
                "fileUrl": "https://test.com/file.pdf",
                "filename": "test.pdf",
                "fileType": "pdf",
                "processingType": "full"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
```

---

## 🚀 Deployment

### Docker Setup

```dockerfile
# Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    ffmpeg \
    tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY pyproject.toml .
RUN pip install -e .

# Download models
COPY scripts/download_models.py .
RUN python download_models.py

# Copy application
COPY src/ ./src/

# Expose port
EXPOSE 8000

# Run
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```yaml
# docker-compose.yml
version: '3.8'

services:
  neo4j:
    image: neo4j:5.15
    ports:
      - "7687:7687"
      - "7474:7474"
    environment:
      NEO4J_AUTH: neo4j/password
      NEO4J_PLUGINS: '["apoc", "graph-data-science"]'
    volumes:
      - neo4j_data:/data
      - ./scripts/setup_neo4j.cypher:/init/setup.cypher

  ollama:
    image: ollama/ollama:latest
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    command: serve

  ai_service:
    build: .
    ports:
      - "8000:8000"
    environment:
      - NEO4J_URI=bolt://neo4j:7687
      - NEO4J_USER=neo4j
      - NEO4J_PASSWORD=password
      - OLLAMA_HOST=http://ollama:11434
      - CONVEX_URL=${CONVEX_URL}
    depends_on:
      - neo4j
      - ollama

volumes:
  neo4j_data:
  ollama_data:
```

### Environment Variables

```bash
# .env
# Neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password

# Ollama
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3

# Embeddings
EMBEDDING_MODEL=all-MiniLM-L6-v2

# Tavily (for web search)
TAVILY_API_KEY=your_key_here

# Convex
CONVEX_URL=https://your-deployment.convex.site

# Processing
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
MAX_FILE_SIZE_MB=100

# Paths
UPLOAD_DIR=data/uploads
PROCESSED_DIR=data/processed
```

---

## ✅ Checklist for Backend Team

### Phase 1: Setup (Week 1)
- [ ] Set up project structure
- [ ] Configure FastAPI with all endpoints
- [ ] Set up Neo4j connection and schema
- [ ] Set up Ollama and download models
- [ ] Download embedding model
- [ ] Create Pydantic models
- [ ] Write configuration management

### Phase 2: Core Processing (Week 2-3)
- [ ] Implement PDF parser (PyMuPDF + Camelot)
- [ ] Implement image parser (Tesseract)
- [ ] Implement audio/video parser (Whisper)
- [ ] Implement web parser (BeautifulSoup)
- [ ] Implement YouTube parser
- [ ] Implement chunking service
- [ ] Implement embedding generation
- [ ] Test all parsers

### Phase 3: Knowledge Graph (Week 3-4)
- [ ] Implement Neo4j client
- [ ] Create graph nodes and relationships
- [ ] Implement entity extraction with LLM
- [ ] Implement vector search
- [ ] Implement graph traversal
- [ ] Test Neo4j integration

### Phase 4: Query & Retrieval (Week 4-5)
- [ ] Implement hybrid retriever
- [ ] Integrate Tavily web search
- [ ] Implement answer generation
- [ ] Add citation tracking
- [ ] Test query pipeline

### Phase 5: Integration (Week 5-6)
- [ ] Implement Convex webhooks
- [ ] Add job progress updates
- [ ] Error handling and retries
- [ ] Add logging and monitoring
- [ ] Integration testing with Convex

### Phase 6: Production (Week 6-7)
- [ ] Docker containerization
- [ ] Performance optimization
- [ ] Load testing
- [ ] Documentation
- [ ] Deployment setup

---

## 📞 Support & Questions

**Questions about Convex integration?**
- Check Convex webhook URLs
- Verify payload formats match schema
- Test with Postman/cURL first

**Neo4j issues?**
- Verify vector index is created
- Check embedding dimensions (384 for MiniLM)
- Test Cypher queries in Neo4j Browser

**LLM/Ollama issues?**
- Ensure model is downloaded (`ollama pull llama3`)
- Check host connectivity
- Monitor memory usage

---

## 🎯 Summary

You are building a Python AI service that:

✅ **Receives** file processing requests from Convex  
✅ **Parses** multimodal content (PDF, audio, video, etc.)  
✅ **Chunks** and embeds text  
✅ **Extracts** entities using LLM  
✅ **Stores** in Neo4j knowledge graph  
✅ **Retrieves** relevant context via vector + graph search  
✅ **Generates** answers with precise citations  
✅ **Reports** results back to Convex via webhooks  

**Key Principles:**
- Async/await for all I/O operations
- Progress updates for long-running jobs
- Robust error handling with retries
- Clean separation of concerns
- Comprehensive logging
- Type safety with Pydantic

**Success Criteria:**
- All files process without errors
- Chunks have proper embeddings
- Entities are accurately extracted
- Queries return relevant answers with citations
- Integration with Convex is seamless
- System scales to handle concurrent requests

Good luck building! 🚀
