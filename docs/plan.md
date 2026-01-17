# SAGE Implementation Plan (Revised: Convex + Python)

## Overview
SAGE (Strategic AI for Goal Driven Enterprises) is a multimodal Graph RAG system. This revised plan utilizes **Convex** for the backend logic, real-time data, and file storage, while **Python** handles the AI-intensive processing (parsing, embeddings, LLM). **Neo4j** remains the core for Knowledge Graph and Vector storage.

**Estimated Total Duration**: 6-8 weeks (single developer, full-time)

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         FRONTEND                                │
│                    React + TypeScript                           │
│         (Real-time updates via Convex subscriptions)            │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      CONVEX BACKEND                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │  Mutations  │  │   Queries   │  │   HTTP Actions          │  │
│  │  - upload   │  │  - getDocs  │  │   - triggerProcessing   │  │
│  │  - saveChunk│  │  - search   │  │   - handleWebhook       │  │
│  │  - addCite  │  │  - getAnswer│  │   (calls Python AI)     │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                    Convex Tables                            ││
│  │  documents | chunks | citations | jobs | entities          ││
│  └─────────────────────────────────────────────────────────────┘│
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                  Convex File Storage                        ││
│  │            PDFs, Images, Audio, Video files                 ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
                              │
                    Webhooks / HTTP Actions
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    PYTHON AI SERVICE                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │   Parsers   │  │  Embeddings │  │   LLM (Ollama)          │  │
│  │  PDF/Audio  │  │  Sentence   │  │   Answer Generation     │  │
│  │  Video/OCR  │  │  Transform  │  │   Entity Extraction     │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
│                              │                                  │
│                              ▼                                  │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │              Neo4j (Knowledge Graph + Vectors)              ││
│  │         Nodes: Chunks, Entities | Vector Index              ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

---

## Phase 1: Project Foundation & Configuration (Week 1)

### 1.1 Project Structure Setup

```
sage/
├── backend/
│   ├── convex/
│   │   ├── _generated/
│   │   ├── schema.ts              # Convex schema definition
│   │   ├── documents.ts           # Document mutations & queries
│   │   ├── chunks.ts              # Chunk operations
│   │   ├── entities.ts            # Entity operations
│   │   ├── citations.ts           # Citation management
│   │   ├── jobs.ts                # Async job tracking
│   │   ├── http.ts                # HTTP actions (call Python AI)
│   │   └── helpers.ts             # Utility functions
│   └── package.json
├── ai_service/
│   ├── src/
│   │   ├── __init__.py
│   │   ├── config/
│   │   │   ├── __init__.py
│   │   │   └── settings.py        # Pydantic settings
│   │   ├── ingestion/
│   │   │   ├── __init__.py
│   │   │   ├── orchestrator.py    # Routes files to parsers
│   │   │   └── connectors/
│   │   │       ├── __init__.py
│   │   │       ├── base.py        # Abstract base parser
│   │   │       ├── pdf_parser.py
│   │   │       ├── image_parser.py
│   │   │       ├── audio_parser.py
│   │   │       ├── video_parser.py
│   │   │       ├── youtube_parser.py
│   │   │       └── web_parser.py
│   │   ├── processing/
│   │   │   ├── __init__.py
│   │   │   ├── chunking.py        # Text splitter logic
│   │   │   └── embeddings.py      # Sentence transformer embeddings
│   │   ├── knowledge_graph/
│   │   │   ├── __init__.py
│   │   │   ├── models.py          # Pydantic models
│   │   │   ├── neo4j_client.py    # Neo4j connection & ops
│   │   │   ├── entity_extractor.py # LLM-based NER
│   │   │   └── graph_builder.py   # Builds KG from content
│   │   ├── retrieval/
│   │   │   ├── __init__.py
│   │   │   ├── vector_search.py   # Neo4j vector search
│   │   │   ├── graph_search.py    # Cypher-based traversal
│   │   │   ├── web_search.py      # Tavily integration
│   │   │   └── hybrid_retriever.py # Combines retrieval methods
│   │   ├── generation/
│   │   │   ├── __init__.py
│   │   │   ├── llm_client.py      # Ollama client wrapper
│   │   │   ├── prompts.py         # Prompt templates
│   │   │   └── synthesizer.py     # Answer generation
│   │   └── api/
│   │       ├── __init__.py
│   │       ├── main.py            # FastAPI app entry
│   │       └── routes/
│   │           ├── __init__.py
│   │           └── ingest.py      # Webhook endpoints
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py
│   │   ├── test_parsers/
│   │   ├── test_processing/
│   │   ├── test_knowledge_graph/
│   │   └── test_retrieval/
│   ├── .env.example
│   ├── pyproject.toml
│   └── README.md
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── Layout/
│   │   │   ├── Upload/
│   │   │   ├── Query/
│   │   │   ├── Sources/
│   │   │   └── Graph/
│   │   ├── hooks/
│   │   ├── services/
│   │   ├── types/
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   └── vite.config.ts
└── docker-compose.yml             # Neo4j + development services
```

### 1.2 Python AI Service Dependencies

Update `ai_service/pyproject.toml`:

```toml
[project]
name = "sage-ai"
version = "0.1.0"
description = "SAGE AI Service - Multimodal Processing & RAG"
requires-python = ">=3.11"

dependencies = [
    # Core
    "pydantic>=2.0",
    "pydantic-settings>=2.0",
    "python-dotenv>=1.0",
    
    # API
    "fastapi>=0.109",
    "uvicorn[standard]>=0.27",
    "httpx>=0.26",
    
    # Document Processing
    "pymupdf>=1.23",
    "pymupdf4llm>=0.0.5",
    "camelot-py[cv]>=0.11",
    "pytesseract>=0.3",
    "pillow>=10.0",
    "opencv-python>=4.8",
    
    # Audio/Video
    "openai-whisper>=20231117",
    "moviepy>=1.0",
    "yt-dlp>=2024.1",
    "pydub>=0.25",
    
    # Web Scraping
    "beautifulsoup4>=4.12",
    "tavily-python>=0.3",
    
    # NLP & Embeddings
    "sentence-transformers>=2.3",
    "langchain>=0.1",
    "langchain-community>=0.0.20",
    "spacy>=3.7",
    
    # Graph Database
    "neo4j>=5.15",
    
    # LLM
    "ollama>=0.1",
    
    # Data Processing
    "pandas>=2.1",
    "numpy>=1.26",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.4",
    "pytest-asyncio>=0.23",
    "pytest-cov>=4.1",
    "ruff>=0.1",
    "mypy>=1.8",
]
```

### 1.3 Configuration Management

Create `ai_service/src/config/settings.py`:

```python
from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    # Neo4j
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "password"
    
    # Ollama
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "smollm2:135m"
    embedding_model: str = "all-MiniLM-L6-v2"
    
    # Tavily
    tavily_api_key: str = ""
    
    # Convex
    convex_url: str = "http://localhost:3210"
    
    # Paths
    upload_dir: Path = Path("data/uploads")
    processed_dir: Path = Path("data/processed")
    
    # Chunking
    chunk_size: int = 1000
    chunk_overlap: int = 200
    
    class Config:
        env_file = ".env"
```

### 1.4 Convex Schema Setup

Create `backend/convex/schema.ts`:

```typescript
import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";

export default defineSchema({
  documents: defineTable({
    filename: v.string(),
    fileType: v.string(),
    uploadedAt: v.number(),
    fileStorageId: v.string(),
    status: v.union(v.literal("processing"), v.literal("completed"), v.literal("failed")),
    userId: v.string(),
    metadata: v.object({
      size: v.number(),
      pageCount: v.optional(v.number()),
    }),
  })
    .index("by_user", ["userId"])
    .index("by_status", ["status"]),

  chunks: defineTable({
    documentId: v.id("documents"),
    content: v.string(),
    embedding: v.array(v.number()),
    pageNumber: v.optional(v.number()),
    timestampStart: v.optional(v.number()),
    timestampEnd: v.optional(v.number()),
    boundingBox: v.optional(v.object({ x: v.number(), y: v.number(), w: v.number(), h: v.number() })),
    chunkIndex: v.number(),
  })
    .index("by_document", ["documentId"])
    .vectorIndex("by_embedding", { vectorField: "embedding", dimensions: 384 }),

  entities: defineTable({
    name: v.string(),
    entityType: v.string(),
    documentId: v.id("documents"),
    metadata: v.object({}),
  })
    .index("by_document", ["documentId"])
    .index("by_name", ["name"]),

  citations: defineTable({
    answerId: v.optional(v.string()),
    sourceType: v.string(),
    sourceFile: v.string(),
    pageNumber: v.optional(v.number()),
    timestampStart: v.optional(v.number()),
    timestampEnd: v.optional(v.number()),
    url: v.optional(v.string()),
    snippet: v.string(),
  }),

  jobs: defineTable({
    documentId: v.id("documents"),
    jobType: v.string(),
    status: v.union(v.literal("pending"), v.literal("running"), v.literal("completed"), v.literal("failed")),
    createdAt: v.number(),
    updatedAt: v.number(),
    error: v.optional(v.string()),
  })
    .index("by_document", ["documentId"])
    .index("by_status", ["status"]),
});
```

### 1.5 Neo4j Schema Setup

Create `scripts/setup_neo4j.cypher`:

```cypher
// Constraints
CREATE CONSTRAINT source_document_id IF NOT EXISTS
FOR (d:SourceDocument) REQUIRE d.id IS UNIQUE;

CREATE CONSTRAINT content_chunk_id IF NOT EXISTS
FOR (c:ContentChunk) REQUIRE c.id IS UNIQUE;

CREATE CONSTRAINT entity_id IF NOT EXISTS
FOR (e:Entity) REQUIRE e.id IS UNIQUE;

// Vector Index for semantic search
CREATE VECTOR INDEX chunk_embeddings IF NOT EXISTS
FOR (c:ContentChunk) ON c.embedding
OPTIONS {indexConfig: {
  `vector.dimensions`: 384,
  `vector.similarity_function`: 'cosine'
}};

// Fulltext index for keyword search
CREATE FULLTEXT INDEX chunk_content IF NOT EXISTS
FOR (c:ContentChunk) ON EACH [c.content];
```

### Deliverables - Phase 1

- [ ] Complete directory structure for backend, ai_service, and frontend
- [ ] Convex schema (`schema.ts`) with all tables and indexes
- [ ] Python `pyproject.toml` with AI service dependencies
- [ ] Environment configuration files (`.env.example`)
- [ ] Neo4j schema initialization script
- [ ] Docker Compose for Neo4j + development services
- [ ] Basic README files for each module
