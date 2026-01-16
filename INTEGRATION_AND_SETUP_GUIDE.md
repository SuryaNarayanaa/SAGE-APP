# SAGE - Complete Integration & Setup Guide

> **Full step-by-step guide to run the entire SAGE application with all three components**

## 📋 Table of Contents

1. [System Architecture Overview](#system-architecture-overview)
2. [Prerequisites](#prerequisites)
3. [Component Setup](#component-setup)
4. [Integration Points](#integration-points)
5. [Running the Full Application](#running-the-full-application)
6. [Testing the Integration](#testing-the-integration)
7. [Troubleshooting](#troubleshooting)
8. [Production Deployment](#production-deployment)

---

## 🏗️ System Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          BROWSER (User Interface)                           │
│                              React + Vite                                   │
│                     Runs on: http://localhost:5173                          │
└────────────────────────┬────────────────────────────────────────────────────┘
                         │
                         │ HTTP/WebSocket (Real-time)
                         │
┌────────────────────────▼────────────────────────────────────────────────────┐
│                      CONVEX BACKEND (Serverless)                            │
│                   Cloud-hosted at convex.site                               │
│                                                                              │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────────┐  │
│  │   Mutations &    │  │  Convex Database │  │   File Storage (Blob)    │  │
│  │     Queries      │  │   (Metadata)     │  │   (PDFs, Images, etc.)   │  │
│  └──────────────────┘  └──────────────────┘  └──────────────────────────┘  │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │ Actions (triggers AI Service)                                        │   │
│  │  - triggerDocumentProcessing()                                       │   │
│  │  - queryAI()                                                         │   │
│  │  - checkAIServiceHealth()                                            │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
└────────────────────────┬────────────────────────────────────────────────────┘
                         │
        ┌────────────────┼────────────────┐
        │                │                │
        │ HTTP Requests  │ Webhooks       │ File URLs
        │ (JSON)         │ (Callbacks)    │ (Downloads)
        │                │                │
        ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    PYTHON AI SERVICE (Your Backend)                         │
│                  FastAPI on: http://localhost:8000                          │
│                                                                              │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐          │
│  │  FastAPI Routes  │  │ File Parsers     │  │  Embeddings      │          │
│  │  - /health       │  │  (PDF, Audio,    │  │  (sentence-      │          │
│  │  - /api/process  │  │   Video, OCR)    │  │   transformers)  │          │
│  │  - /api/query    │  │                  │  │                  │          │
│  │  - /api/...      │  │                  │  │                  │          │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘          │
│                                                                              │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐          │
│  │ Neo4j Knowledge  │  │  Ollama LLM      │  │  Entity          │          │
│  │  Graph           │  │  (local)         │  │  Extraction      │          │
│  │  (Knowledge)     │  │  llama3, etc.    │  │  (NER + NED)     │          │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘          │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │ Retrieval Pipeline                                                   │   │
│  │  - Vector Search (embeddings in Neo4j)                              │   │
│  │  - Graph Search (Cypher queries)                                    │   │
│  │  - Hybrid Retrieval (combine both)                                  │   │
│  │  - Web Search (Tavily API - optional)                              │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
└────────────────────────┬─────────────────────┬────────────────────────────────┘
                         │                     │
                         │ Webhooks            │ Direct Queries
                         │ (results)           │ (Neo4j/Ollama)
                         │                     │
        ┌────────────────▼─────────────────────▼──────────┐
        │                                                  │
        ▼                                                  ▼
┌─────────────────────────┐                    ┌──────────────────────┐
│  NEO4J GRAPH DATABASE   │                    │  OLLAMA (Local LLM)  │
│  bolt://localhost:7687  │                    │  http://localhost... │
│                         │                    │                      │
│  - Document Nodes       │                    │  Models:             │
│  - Chunk Nodes          │                    │  - llama3 (70B)      │
│  - Entity Nodes         │                    │  - nomic-embed-text  │
│  - Relationships        │                    │  - mistral           │
│  - Vector Embeddings    │                    │  - neural-chat       │
│  - Indices              │                    │                      │
└─────────────────────────┘                    └──────────────────────┘
```

## Key Data Flows

### 1. File Upload → Processing → Knowledge Graph

```
Browser (Frontend)
  └─> Upload file
       └─> Convex Storage API
            └─> File stored in Convex Blob Storage
                 └─> Convex Action triggered
                      └─> POST /api/process to AI Service
                           └─> Download file from Convex URL
                                └─> Parse (PDF/Audio/Video/Image)
                                     └─> Chunk text
                                          └─> Generate embeddings
                                               └─> Extract entities (LLM)
                                                    └─> Store in Neo4j
                                                         └─> Webhook to Convex
                                                              └─> Store metadata
                                                                   └─> Real-time update
                                                                        └─> Frontend sees "completed"
```

### 2. Query → Retrieval → Answer Generation

```
Browser (Frontend)
  └─> Ask question
       └─> Convex Action (queryAI)
            └─> POST /api/query to AI Service
                 └─> Generate query embedding
                      └─> Vector search in Neo4j
                           └─> Graph traversal for context
                                └─> Optional: Web search (Tavily)
                                     └─> Combine results
                                          └─> Generate answer (Ollama LLM)
                                               └─> Return with citations
                                                    └─> Update Convex
                                                         └─> Real-time to frontend
```

---

## ✅ Prerequisites

### System Requirements

- **OS**: Linux, macOS, or Windows (with WSL2)
- **RAM**: Minimum 16GB (32GB recommended for LLMs)
- **Storage**: 50GB available (for models + data)
- **GPU**: Optional but recommended (NVIDIA with CUDA support)

### Required Software

#### 1. Node.js & Bun (for Frontend)
```bash
# Install Node.js 18+ or Bun
curl -fsSL https://bun.sh/install | bash
# or
brew install node  # macOS
# or
nvm install 18
```

**Verify:**
```bash
node --version  # v18+
bun --version   # 1.0+
```

#### 2. Python 3.11+ (for AI Service)
```bash
python --version  # Should be 3.11+
pip install uv    # Modern Python package manager
```

**Verify:**
```bash
python3 --version
pip --version
uv --version
```

#### 3. Docker & Docker Compose (for Neo4j & Ollama)
```bash
# macOS
brew install docker docker-compose

# Linux
sudo apt-get install docker.io docker-compose

# Windows
# Download Docker Desktop from docker.com
```

**Verify:**
```bash
docker --version   # Docker 24+
docker-compose --version  # 2.20+
```

#### 4. Git (for version control)
```bash
git --version      # git 2.40+
```

### Optional Tools

- **VS Code** - Editor (recommended)
- **Neo4j Browser** - Visualize graph: http://localhost:7474
- **Postman** - API testing
- **Ollama CLI** - Test LLM locally (if not using Docker)

---

## 🛠️ Component Setup

### Step 1: Clone & Initialize Repository

```bash
# Clone or navigate to project
cd /home/surya/Projects/SAGE

# Initialize git if needed
git init
git add .
git commit -m "Initial commit"

# Verify structure
ls -la
# Should see: ai_service/, frontend/, convex/, docker-compose.yml, etc.
```

### Step 2: Set Up Environment Variables

#### A. Frontend (.env)

```bash
cd frontend
cat > .env.local << 'EOF'
# Convex
VITE_CONVEX_URL=https://your-deployment.convex.cloud

# Clerk (if using authentication)
VITE_CLERK_PUBLISHABLE_KEY=pk_test_...

# AI Service (for direct calls if needed)
VITE_AI_SERVICE_URL=http://localhost:8000

# Other
VITE_ENVIRONMENT=development
EOF
```

**Get CONVEX_URL from:**
1. Run `convex env` in project
2. Or from https://dashboard.convex.dev

#### B. AI Service (.env)

```bash
cd ../ai_service
cat > .env << 'EOF'
# Neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password123

# Ollama
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3

# Embeddings
EMBEDDING_MODEL=all-MiniLM-L6-v2
EMBEDDING_DIMENSION=384

# Tavily Web Search (optional)
TAVILY_API_KEY=

# Convex
CONVEX_URL=https://your-deployment.convex.cloud

# Processing
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
MAX_FILE_SIZE_MB=100
MAX_WORKERS=4

# Logging
LOG_LEVEL=INFO

# Server
API_HOST=0.0.0.0
API_PORT=8000
RELOAD=true
EOF
```

### Step 3: Install Dependencies

#### A. Frontend
```bash
cd frontend
bun install
# or
npm install
```

#### B. AI Service
```bash
cd ../ai_service
pip install -e .[dev]
# or
uv pip install -e .[dev]
```

**Install may take 5-10 minutes.**

#### C. Convex Backend
```bash
cd ../convex
npm install
```

---

## 🚀 Running the Full Application

### Option 1: Using Docker Compose (Recommended)

This is the easiest way to get everything running.

#### Step 1: Start Neo4j & Ollama

```bash
cd /home/surya/Projects/SAGE

# Start Docker containers
docker-compose up -d

# Wait for services to be healthy (30-60 seconds)
docker-compose ps

# Should see:
# CONTAINER ID  IMAGE              STATUS
# ...           neo4j:5.15         Up (healthy)
# ...           ollama/ollama      Up
```

**Verify Neo4j is ready:**
```bash
curl http://localhost:7474  # Should respond with HTML
```

**Verify Ollama is ready:**
```bash
curl http://localhost:11434/api/tags
# Should return: {"models":[{"name":"llama3:latest",...}]}
```

#### Step 2: Start AI Service

```bash
cd ai_service

# Install dependencies (if not done yet)
pip install -e .

# Run the service
uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

# You should see:
# INFO:     Uvicorn running on http://0.0.0.0:8000
```

**Test in another terminal:**
```bash
curl http://localhost:8000/health

# Should return:
# {"status":"healthy","services":{"neo4j":"connected",...}}
```

#### Step 3: Start Convex Backend

```bash
cd convex

# Start Convex dev server
npx convex dev

# First time will ask you to authenticate
# Follow the prompts to create/select a project
```

**You should see:**
```
✔ Initializing Convex
✔ Authenticated as your@email.com
✔ Running at https://your-deployment.convex.cloud
✔ Dashboard at https://dashboard.convex.dev/p/...
```

#### Step 4: Start Frontend

```bash
cd frontend

# Start dev server
bun run dev
# or
npm run dev

# You should see:
# ➜ Local: http://localhost:5173/
```

#### Step 5: Open in Browser

```bash
# Open http://localhost:5173 in your browser
# You should see the SAGE application
```

---

### Option 2: Manual Setup (Without Docker)

If you prefer to run everything locally without Docker:

#### A. Start Neo4j Locally

```bash
# macOS
brew services start neo4j

# Linux
sudo systemctl start neo4j

# Or download from https://neo4j.com/download/

# Access: http://localhost:7474
# Default credentials: neo4j / neo4j (change password on first login)
```

#### B. Install & Start Ollama

```bash
# macOS
brew install ollama
brew services start ollama

# Linux
curl https://ollama.ai/install.sh | sh
systemctl start ollama

# Or download from https://ollama.ai

# Download models
ollama pull llama3           # Main LLM (4.7GB)
ollama pull nomic-embed-text # Embeddings model

# Verify
curl http://localhost:11434/api/tags
```

#### C. Start AI Service

```bash
cd ai_service
pip install -e .
uvicorn src.api.main:app --reload --port 8000
```

#### D. Start Convex

```bash
cd convex
npx convex dev
```

#### E. Start Frontend

```bash
cd frontend
bun run dev
```

---

## 🔗 Integration Points

### 1. Frontend ↔ Convex

**Type**: WebSocket + HTTP (Real-time)

**How it works:**
- Frontend connects to Convex via `ConvexProvider`
- Uses `useQuery()` for real-time data
- Uses `useMutation()` for mutations
- Uses `useAction()` for long-running tasks

**Example Flow:**
```tsx
// Frontend component
const documents = useQuery(api.documents.getWorkspaceDocuments, { 
  workspaceId 
});

// Real-time: Updates automatically when data changes
// No polling needed!
```

**See**: `frontend/src/components/` for examples

---

### 2. Convex ↔ AI Service

**Type**: HTTP POST (Actions call AI Service)

**How it works:**

#### a. Convex → AI Service (Request)

```
POST http://localhost:8000/api/process
```

**Convex Code** (in `convex/actions.ts`):
```typescript
export const triggerDocumentProcessing = action({
  args: { documentId: v.id("documents") },
  handler: async (ctx, args) => {
    const response = await fetch(
      "http://localhost:8000/api/process",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          documentId: args.documentId,
          jobId: crypto.randomUUID(),
          fileUrl: downloadUrl,
          filename: doc.filename,
          fileType: doc.fileType,
          processingType: "full"
        })
      }
    );
    return response.json();
  }
});
```

#### b. AI Service → Convex (Webhook Callback)

```
POST https://your-deployment.convex.site/webhook/processing-complete
```

**AI Service Code** (in `ai_service/config/convex_client.py`):
```python
async def send_processing_complete(
    document_id: str,
    status: str,
    chunks: List[Dict],
    entities: List[Dict],
    error: Optional[str] = None
):
    webhook_url = f"{self.convex_url}/webhook/processing-complete"
    
    response = await self.client.post(
        webhook_url,
        json={
            "documentId": document_id,
            "status": status,
            "chunks": chunks,
            "entities": entities,
            "error": error
        }
    )
```

**Convex Webhook Handler** (in `convex/actions.ts`):
```typescript
export const httpAction = httpAction({
  path: "/webhook/processing-complete",
  method: "POST",
  handler: async (ctx, request) => {
    const data = await request.json();
    
    // Update document status
    await ctx.runMutation(api.documents.updateDocument, {
      documentId: data.documentId,
      status: "completed",
      chunks: data.chunks,
      entities: data.entities
    });
    
    return new Response(JSON.stringify({ success: true }));
  }
});
```

---

### 3. AI Service ↔ Neo4j

**Type**: Direct Connection (Bolt Protocol)

**How it works:**

```python
# AI Service connects directly to Neo4j
from neo4j import AsyncGraphDatabase

driver = AsyncGraphDatabase.driver(
    "bolt://localhost:7687",
    auth=("neo4j", "password123")
)

# Store processed data
async with driver.session() as session:
    await session.run(
        """
        CREATE (c:ContentChunk {
            id: $chunkId,
            content: $content,
            embedding: $embedding,
            chunkIndex: $chunkIndex
        })
        """
    )
```

**Data Flow:**
1. AI Service parses document
2. Generates embeddings for chunks
3. Creates nodes in Neo4j
4. Stores vector embeddings
5. Creates relationships

**See**: `ai_service/src/knowledge_graph/neo4j_client.py`

---

### 4. AI Service ↔ Ollama

**Type**: HTTP REST API

**How it works:**

```python
import ollama

# Generate text
response = ollama.chat(
    model="llama3",
    messages=[
        {"role": "system", "content": "You are helpful..."},
        {"role": "user", "content": "What is..."}
    ]
)

# Extract entities
entities = ollama.generate(
    model="llama3",
    prompt="Extract entities from: ..."
)
```

**Data Flow:**
1. AI Service prepares prompt with context
2. Sends to Ollama via HTTP
3. Ollama processes with LLM
4. Returns generated text
5. AI Service parses and formats response

**See**: `ai_service/src/generation/llm_client.py`

---

## 🧪 Testing the Integration

### 1. Test Health Checks

```bash
# Frontend is running
curl http://localhost:5173  # Should return HTML

# Convex is running
curl https://your-deployment.convex.site  # Should respond

# AI Service is running
curl http://localhost:8000/health
# Should return: {"status":"healthy",...}

# Neo4j is running
curl -u neo4j:password123 http://localhost:7474
# Should return HTML

# Ollama is running
curl http://localhost:11434/api/tags
# Should return models list
```

### 2. Test File Upload (E2E)

**In Frontend:**

1. Open http://localhost:5173
2. Click "Upload Document"
3. Select a PDF file
4. Watch progress bar
5. Check Neo4j for created nodes:
   ```bash
   # http://localhost:7474/browser
   # Query: MATCH (d:SourceDocument) RETURN d LIMIT 10
   ```

### 3. Test Query (E2E)

**In Frontend:**

1. After document is processed
2. Click "Ask a Question"
3. Type: "Summarize the document"
4. Watch for answer generation
5. Check Neo4j for query nodes:
   ```bash
   # http://localhost:7474/browser
   # Query: MATCH (q:Query) RETURN q LIMIT 5
   ```

### 4. Manual API Testing

#### Test AI Service directly:

```bash
# 1. Health check
curl http://localhost:8000/health

# 2. Process a document (requires actual file)
curl -X POST http://localhost:8000/api/process \
  -H "Content-Type: application/json" \
  -d '{
    "documentId": "test_123",
    "jobId": "job_456",
    "fileUrl": "https://example.com/file.pdf",
    "filename": "test.pdf",
    "fileType": "pdf",
    "processingType": "full"
  }'

# 3. Query AI
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "queryId": "query_789",
    "question": "What is AI?",
    "documentIds": []
  }'
```

#### Test Neo4j:

```bash
# Access Neo4j Browser: http://localhost:7474
# Username: neo4j
# Password: password123

# Queries to try:
MATCH (n) RETURN count(n) as nodeCount
MATCH (d:SourceDocument) RETURN d LIMIT 5
MATCH (c:ContentChunk) RETURN count(c) as chunkCount
MATCH (e:Entity) RETURN e LIMIT 10
MATCH (n)-[r]-(m) RETURN n, r, m LIMIT 20
```

#### Test Ollama:

```bash
# List models
curl http://localhost:11434/api/tags

# Test generation
curl http://localhost:11434/api/generate \
  -d '{
    "model": "llama3",
    "prompt": "What is machine learning?",
    "stream": false
  }'
```

---

## 📊 Monitoring & Debugging

### Check Logs

#### Frontend Logs
```bash
# In browser: F12 → Console
# Or watch terminal running `bun run dev`
```

#### Convex Logs
```bash
# Check terminal running `npx convex dev`
# Or dashboard: https://dashboard.convex.dev
```

#### AI Service Logs
```bash
# In terminal running uvicorn
# Or file: logs/app.log

# Change log level in .env
LOG_LEVEL=DEBUG
```

#### Docker Logs
```bash
# Neo4j logs
docker-compose logs neo4j

# Ollama logs
docker-compose logs ollama

# AI Service logs
docker-compose logs ai-service

# Follow logs in real-time
docker-compose logs -f
```

---

### Database Inspection

#### Neo4j (http://localhost:7474)

```cypher
# Count nodes
MATCH (n) RETURN labels(n), count(*) as count

# See documents
MATCH (d:SourceDocument) RETURN d

# See chunks
MATCH (c:ContentChunk) RETURN c LIMIT 10

# See entities
MATCH (e:Entity) RETURN e LIMIT 10

# See relationships
MATCH (n)-[r]->(m) RETURN type(r), count(*) as count

# Check vector search
CALL db.index.vector.queryNodes('chunk_embeddings', 5, [0.1, 0.2, ...])
```

#### Convex (https://dashboard.convex.dev)

1. Go to https://dashboard.convex.dev
2. Select your project
3. Browse tables:
   - users
   - documents
   - chunks
   - entities
   - queries
4. View real-time data

---

## 🐛 Troubleshooting

### Issue: "Connection refused" on port 7687

**Cause**: Neo4j not running

**Fix**:
```bash
# Option 1: Docker
docker-compose up neo4j -d

# Option 2: Brew (macOS)
brew services start neo4j

# Option 3: Manual
neo4j start
```

### Issue: "Ollama model not found"

**Cause**: Models not downloaded

**Fix**:
```bash
# Download models
ollama pull llama3
ollama pull nomic-embed-text

# Or in Docker:
docker-compose up ollama -d
# (Wait for models to download - ~10min)
```

### Issue: "AI Service health check fails"

**Cause**: Dependencies not installed or services not running

**Fix**:
```bash
# 1. Check Neo4j is running
curl http://localhost:7474

# 2. Check Ollama is running
curl http://localhost:11434/api/tags

# 3. Check AI Service logs
# Look for: ERROR | Connection refused | Import error

# 4. Reinstall dependencies
cd ai_service
pip install -e . --force-reinstall
```

### Issue: "Document processing fails"

**Cause**: Parser missing or LLM not responding

**Check logs:**
```bash
# AI Service logs
# Look for: ERROR | traceback

# Or test manually:
curl http://localhost:8000/api/process \
  -H "Content-Type: application/json" \
  -d '{"documentId":"test","jobId":"j1",...}'
```

### Issue: "Convex webhook not working"

**Cause**: Wrong URL or auth issues

**Check:**
```bash
# 1. Verify Convex URL in .env
# Should be like: https://your-project.convex.cloud

# 2. Check Convex logs
# In dashboard or terminal

# 3. Test webhook manually
curl -X POST https://your-project.convex.cloud/webhook/processing-complete \
  -H "Content-Type: application/json" \
  -d '{...}'
```

### Issue: "Frontend can't connect to Convex"

**Cause**: Wrong VITE_CONVEX_URL

**Fix**:
```bash
# Get correct URL
convex env  # In convex/ directory

# Update frontend/.env.local
VITE_CONVEX_URL=https://your-actual-url.convex.cloud
```

### Issue: "Out of memory"

**Cause**: LLM models too large for available RAM

**Solution**:
```bash
# Use smaller models
# In .env:
OLLAMA_MODEL=mistral  # Smaller than llama3

# Or increase system RAM
# Minimum: 16GB
# Recommended: 32GB+
```

---

## 📦 Project Structure Map

```
SAGE/
├── frontend/                  # React + Vite app
│   ├── src/
│   │   ├── components/       # React components
│   │   ├── lib/              # Utilities
│   │   └── App.tsx           # Main app
│   ├── .env.local            # Frontend config
│   └── package.json
│
├── convex/                    # Serverless backend
│   ├── *.ts                  # Backend functions
│   ├── schema.ts             # Database schema
│   └── _generated/           # Auto-generated types
│
├── ai_service/               # Python AI backend
│   ├── src/
│   │   ├── api/              # FastAPI routes
│   │   ├── ingestion/        # File parsing
│   │   ├── processing/       # Chunking, embeddings
│   │   ├── knowledge_graph/  # Neo4j integration
│   │   ├── retrieval/        # Search & retrieval
│   │   └── generation/       # Answer generation
│   ├── .env                  # AI service config
│   ├── pyproject.toml        # Python dependencies
│   └── Dockerfile
│
├── docker-compose.yml        # Neo4j + Ollama
├── .gitignore
└── README.md
```

---

## 🚢 Production Deployment

### Architecture for Production

```
┌─────────────────────────┐
│   Frontend (React)      │
│   Deployed on:          │
│   - Vercel              │
│   - Netlify             │
│   - AWS S3 + CloudFront │
└────────────┬────────────┘
             │
             │ HTTPS
             │
┌────────────▼────────────────────────┐
│   Convex Backend (Serverless)       │
│   Already hosted: convex.site       │
│   No deployment needed!             │
└────────────┬───────────────────────┐
             │                       │
             │ HTTPS                 │ HTTPS
             │                       │
   ┌─────────▼──────────┐   ┌───────▼──────────┐
   │ Python AI Service  │   │ Neo4j (Cloud)    │
   │ Deploy on:         │   │ Deploy on:       │
   │ - AWS EC2/ECS      │   │ - Neo4j Aura     │
   │ - Google Cloud Run │   │ - AWS Neptune    │
   │ - Azure Container  │   │ - Self-hosted    │
   │ - Railway          │   │   (VM)           │
   │ - Render.com       │   │                  │
   └────────────────────┘   └──────────────────┘
             │
             │ Bolt Protocol
             │
        ┌────▼─────────┐
        │  Ollama LLM   │
        │  (Embedded or │
        │   separate)   │
        └───────────────┘
```

### Step 1: Deploy Frontend

```bash
cd frontend

# Build for production
bun run build
# or
npm run build

# Deploy to Vercel (easiest)
npm i -g vercel
vercel --prod

# Or deploy to Netlify
npm i -g netlify-cli
netlify deploy --prod --dir=dist
```

### Step 2: Deploy AI Service

#### Option A: AWS ECS (Recommended)

```bash
cd ai_service

# Build Docker image
docker build -t sage-ai-service .

# Push to ECR
aws ecr create-repository --repository-name sage-ai-service
docker tag sage-ai-service:latest {aws_account}.dkr.ecr.{region}.amazonaws.com/sage-ai-service:latest
docker push {aws_account}.dkr.ecr.{region}.amazonaws.com/sage-ai-service:latest

# Create ECS task definition (use AWS Console or CLI)
# Set environment variables
# Deploy to ECS cluster
```

#### Option B: Google Cloud Run

```bash
# Build image
gcloud builds submit --tag gcr.io/PROJECT_ID/sage-ai-service

# Deploy
gcloud run deploy sage-ai-service \
  --image gcr.io/PROJECT_ID/sage-ai-service:latest \
  --region us-central1 \
  --memory 8Gi \
  --cpu 4 \
  --set-env-vars "NEO4J_URI=...,OLLAMA_HOST=..."
```

#### Option C: Railway

```bash
# Install CLI
npm i -g railway

# Deploy
railway up

# Link environment variables
railway link
```

### Step 3: Deploy Neo4j

#### Neo4j Aura (Fully Managed - Easiest)

1. Go to https://neo4j.com/aura/
2. Sign up for Aura
3. Create instance
4. Run init script:
```bash
# Download Aura connection string
# Update ai_service/.env:
NEO4J_URI=neo4j+s://...aura.neo4j.io
NEO4J_USER=neo4j
NEO4J_PASSWORD=...
```

#### Or Self-Hosted VM

```bash
# AWS EC2 example
# 1. Launch Ubuntu 22.04 instance
# 2. SSH in
ssh -i key.pem ubuntu@instance-ip

# 3. Install Docker
sudo apt-get update
sudo apt-get install docker.io

# 4. Run Neo4j
docker run -d \
  --name neo4j \
  -p 7474:7474 \
  -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password \
  neo4j:5.15

# 5. Setup security group to allow ports 7474, 7687
```

### Step 4: Update Configuration

Update all `.env` and environment variable references:

```bash
# frontend/.env.local
VITE_CONVEX_URL=https://your-project.convex.cloud
VITE_AI_SERVICE_URL=https://ai-service.example.com

# ai_service/.env
NEO4J_URI=neo4j+s://...aura.neo4j.io  # Use Aura or your VMs
NEO4J_USER=neo4j
NEO4J_PASSWORD=...
CONVEX_URL=https://your-project.convex.cloud
```

### Step 5: Enable HTTPS Everywhere

- **Frontend**: Automatic (Vercel, Netlify, etc.)
- **AI Service**: Use load balancer (AWS ALB, Google Cloud LB)
- **Neo4j**: Automatic for Aura, manual for self-hosted
- **Convex**: Already HTTPS

### Step 6: Monitor in Production

```bash
# Frontend
# Vercel/Netlify dashboards

# Convex
# https://dashboard.convex.dev

# AI Service
# AWS CloudWatch / Google Cloud Logging

# Neo4j
# Aura Console or Neo4j Desktop
```

---

## ✅ Final Checklist

### Before Going Live

- [ ] Frontend builds without errors (`bun run build`)
- [ ] All environment variables set correctly
- [ ] Convex deployed and working
- [ ] AI Service deployed and healthy
- [ ] Neo4j deployed and accessible
- [ ] Ollama running (embedded or separate)
- [ ] SSL/TLS certificates installed
- [ ] Monitoring and logging configured
- [ ] Backup strategy in place
- [ ] Rate limiting configured
- [ ] Error handling tested
- [ ] Load testing completed

### After Going Live

- [ ] Monitor error rates
- [ ] Check database growth
- [ ] Monitor API latency
- [ ] User feedback collected
- [ ] Performance metrics tracked
- [ ] Automated backups running

---

## 📞 Support & Resources

### Documentation
- **Convex**: https://docs.convex.dev
- **Neo4j**: https://neo4j.com/docs
- **Ollama**: https://github.com/ollama/ollama
- **FastAPI**: https://fastapi.tiangolo.com

### Useful Commands

```bash
# Restart everything
docker-compose down
docker-compose up -d

# Check all services
docker-compose ps

# View real-time logs
docker-compose logs -f

# Clean up Docker
docker-compose down -v  # Remove volumes

# Reset data (CAREFUL!)
docker volume rm sage_neo4j_data
docker volume rm sage_ollama_models

# Hard reset (CAREFUL!)
docker-compose down -v
docker system prune -a
```

---

## 🎯 Summary

You now have a complete SAGE system with:

✅ **Frontend** - React UI for users  
✅ **Backend** - Convex for data management  
✅ **AI Engine** - Python service for processing  
✅ **Knowledge Graph** - Neo4j for semantic search  
✅ **LLM** - Ollama for answer generation  
✅ **Integration** - HTTP webhooks connecting all parts  

The system is designed to:
- 📁 Process documents (PDF, audio, video, images)
- 🔍 Extract knowledge graphs and entities
- 🧠 Generate semantic embeddings
- 💡 Answer questions with citations
- 📊 Track usage and analytics
- 🔐 Handle user authentication
- 🚀 Scale to production

All components are properly integrated and can communicate with each other through well-defined APIs.

Good luck! 🎉
