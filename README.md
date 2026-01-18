# 🧠 SAGE - Strategic AI for Goal-Driven Enterprises

**Multimodal Graph RAG System** - Transform your documents, videos, and web content into an intelligent knowledge graph.

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.11+-blue.svg)
![Node](https://img.shields.io/badge/node-18+-green.svg)

---

## 🌟 Features

### Document Processing
- **📄 PDFs** - Text extraction with table detection and OCR for scanned documents
- **🎥 Videos** - Automatic transcription with timestamps using Whisper
- **🎵 Audio** - Speech-to-text processing
- **🖼️ Images** - OCR text extraction using Tesseract and vision models
- **🌐 Web Pages** - Content extraction and parsing
- **▶️ YouTube** - Video download and automatic transcription

### Knowledge Graph
- **Entity Extraction** - Automatically identify people, organizations, locations, dates, events, and concepts
- **Relationship Detection** - Discover connections between entities
- **Graph Storage** - Neo4j with vector and fulltext indexes for fast queries
- **Visualization** - Interactive force-directed graph explorer

### Intelligent Retrieval
- **Vector Search** - Semantic similarity using embeddings
- **Graph Search** - Entity-based traversal and relationship discovery
- **Web Search** - Real-time augmentation with Tavily
- **Hybrid Ranking** - Combined scoring from all sources
- **Query Expansion** - Generate alternative queries for better recall
- **Re-ranking** - Cross-encoder relevance scoring

### AI Generation
- **RAG Answers** - Cited responses from retrieved context
- **Streaming** - Real-time response streaming
- **Conversations** - Multi-turn chat with history
- **Summarization** - Automatic document summaries
- **Multiple LLM Providers** - OpenRouter (primary), Gemini, and Ollama (local)

---

## 🏗️ Architecture

```
┌─────────────────┐       ┌──────────────────┐       ┌─────────────────┐
│   Frontend      │◄─────►│  Convex Backend  │◄─────►│  AI Service     │
│   (Next.js)     │       │  (TypeScript)    │       │  (Python)       │
└─────────────────┘       └──────────────────┘       └─────────────────┘
                                   │                           │
                                   │                           │
                                   ▼                           ▼
                          ┌─────────────────┐       ┌─────────────────┐
                          │  File Storage   │       │  Neo4j Graph    │
                          │   (Convex)      │       │   Database      │
                          └─────────────────┘       └─────────────────┘
```

### Components

- **Frontend** - React/Next.js with real-time updates via Convex
- **Convex Backend** - Serverless backend for data storage and real-time sync
- **AI Service** - Python FastAPI service for document processing and RAG
- **Neo4j** - Graph database for knowledge graph storage and queries

---

## 🚀 Quick Start

### Prerequisites

- **Python** 3.11+
- **Node.js** 18+
- **Docker** and Docker Compose (for Neo4j and Ollama)
- **Git**

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/SAGE.git
   cd SAGE
   ```

2. **Set up Python AI Service**
   ```bash
   cd ai_service
   
   # Install dependencies
   pip install -e .[dev]
   # or with uv: uv pip install -e .[dev]
   
   # Copy environment template
   cp .env.example .env
   
   # Edit .env and add your API keys
   nano .env
   ```

3. **Set up Convex Backend**
   ```bash
   cd ../convex
   npm install
   
   # Create .env.local
   cp .env.example .env.local
   
   # Edit and add Convex deployment URL
   nano .env.local
   ```

4. **Set up Frontend**
   ```bash
   cd ../frontend
   npm install
   
   # Create .env.local
   cp .env.example .env.local
   
   # Edit and add Convex URL
   nano .env.local
   ```

5. **Start Services with Docker**
   ```bash
   cd ..
   docker-compose up -d
   ```

   This starts:
   - Neo4j on `http://localhost:7474` (Bolt: `bolt://localhost:7687`)
   - Ollama on `http://localhost:11434`

6. **Run the AI Service**
   ```bash
   cd ai_service
   uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
   ```

7. **Run Convex Backend** (in another terminal)
   ```bash
   cd convex
   npx convex dev
   ```

8. **Run Frontend** (in another terminal)
   ```bash
   cd frontend
   npm run dev
   ```

9. **Access the application**
   - Frontend: http://localhost:5173
   - AI Service API: http://localhost:8000/docs
   - Neo4j Browser: http://localhost:7474

---

## ⚙️ Configuration

### Environment Variables

#### AI Service (`ai_service/.env`)

```bash
# Neo4j Configuration
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password_here
NEO4J_DATABASE=neo4j

# LLM Configuration (Primary: OpenRouter)
OPENROUTER_API_KEY=your_openrouter_key_here
OPENROUTER_MODEL=nvidia/nemotron-3-nano-30b-a3b:free

# Gemini (Fallback 1)
GEMINI_API_KEY=your_gemini_key_here
GEMINI_MODEL=gemini-2.0-flash-lite

# Ollama (Fallback 2 - Local)
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=smollm2:135m

# Embeddings
EMBEDDING_MODEL=all-MiniLM-L6-v2
EMBEDDING_DIMENSIONS=384

# Web Search (Optional)
TAVILY_API_KEY=your_tavily_key_here

# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
API_DEBUG=false
CORS_ORIGINS=http://localhost:5173,http://localhost:3000

# Processing
MAX_FILE_SIZE_MB=100
WHISPER_MODEL=base
```

### Getting API Keys

- **OpenRouter**: https://openrouter.ai/ (Free tier available)
- **Gemini**: https://makersuite.google.com/app/apikey (Free quota)
- **Tavily**: https://tavily.com/ (Free tier: 1000 searches/month)

---

## 📖 Usage

### Upload a Document

1. Navigate to the web interface
2. Click "Upload Document"
3. Select a file (PDF, video, audio, image)
4. Wait for processing (you'll see real-time progress)
5. View extracted entities and relationships in the knowledge graph

### Query Your Knowledge

1. Click "Ask a Question"
2. Type your query (e.g., "What are the main topics discussed?")
3. Get AI-generated answers with source citations
4. Explore related entities in the knowledge graph

### Explore the Knowledge Graph

1. Navigate to "Graph Explorer"
2. View all entities and their relationships
3. Click on entities to see details
4. Filter by entity type (person, organization, concept, etc.)

---

## 🛠️ Development

### Run Tests

```bash
cd ai_service
pytest
pytest --cov=src  # with coverage
```

### Lint Code

```bash
# Check code quality
ruff check .

# Auto-fix issues
ruff check . --fix

# Format code
ruff format .
```

### Type Checking

```bash
mypy .
```

### Project Structure

```
SAGE/
├── ai_service/          # Python AI service
│   ├── src/
│   │   ├── api/         # FastAPI routes
│   │   ├── ingestion/   # Document parsers
│   │   ├── processing/  # Chunking, embeddings
│   │   ├── knowledge_graph/  # Neo4j integration
│   │   ├── retrieval/   # RAG retrieval
│   │   └── generation/  # LLM generation
│   └── tests/           # Unit and integration tests
├── convex/              # Convex backend
│   ├── documents.ts     # Document management
│   ├── queries.ts       # Query handling
│   ├── http.ts          # Webhook endpoints
│   └── schema.ts        # Data schema
├── frontend/            # Next.js frontend
│   └── src/
│       ├── components/  # React components
│       ├── pages/       # Next.js pages
│       └── lib/         # Utilities
├── docs/                # Documentation
└── docker-compose.yml   # Docker services
```

---

## 🔒 Security

- **CORS Protection** - Configured allowed origins, no wildcards
- **Input Validation** - File size limits and type checking
- **Parameterized Queries** - SQL injection prevention in Cypher
- **Webhook Authentication** - HMAC signature verification
- **Secret Management** - Environment variables, no hardcoded secrets

See `docs/COMPREHENSIVE_ANALYSIS_AND_ROADMAP.md` for the complete security audit.

---

## 📊 Performance

- **Average Document Processing**: <30s per document
- **Query Latency**: <3s per query (P95: <5s)
- **Supported File Size**: Up to 100MB (configurable)
- **Concurrent Processing**: Multi-worker support

---

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Follow code style guidelines (run `ruff format .`)
4. Write tests for new features
5. Commit your changes (`git commit -m 'Add amazing feature'`)
6. Push to the branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

---

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

---

## 🙏 Acknowledgments

- **LangChain** - RAG framework inspiration
- **Neo4j** - Graph database
- **Convex** - Serverless backend
- **OpenAI/Whisper** - Audio transcription
- **Sentence Transformers** - Embedding models
- **FastAPI** - Python web framework

---

## 📮 Support

- **Documentation**: [docs/](./docs/)
- **Issues**: [GitHub Issues](https://github.com/yourusername/SAGE/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/SAGE/discussions)

---

## 🗺️ Roadmap

See `docs/COMPREHENSIVE_ANALYSIS_AND_ROADMAP.md` for the complete roadmap.

### Current Progress: ~65% Complete

**Recently Completed** ✅
- CORS security fixes
- SQL injection prevention
- File upload validation
- Webhook authentication
- Comprehensive documentation

**In Progress** 🚧
- API key authentication system
- Usage tracking and quotas
- Advanced graph visualization

**Planned** 📅
- Stripe payment integration
- Team collaboration features
- Admin dashboard
- Mobile app

---

<p align="center">Made with ❤️ for knowledge workers everywhere</p>
