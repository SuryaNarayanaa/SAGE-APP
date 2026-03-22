# SAGE AI Service

Python AI Service for SAGE (Strategic AI for Goal-Driven Enterprises). This service handles multimodal document processing, knowledge graph construction, and RAG-based question answering.

## Features

- **Multimodal Parsing**: PDF, images (OCR), audio, video, YouTube, and web pages
- **Knowledge Graph**: Entity extraction and relationship building with Neo4j
- **Vector Search**: Semantic similarity search using sentence transformers
- **Hybrid Retrieval**: Combines vector, graph, and web search
- **RAG Generation**: Answers with verifiable citations

## Architecture

```
ai_service/
├── src/
│   ├── config/          # Settings and configuration
│   ├── ingestion/       # Document parsers and orchestration
│   │   └── connectors/  # PDF, Audio, Video, Image, YouTube, Web parsers
│   ├── processing/      # Chunking and embeddings
│   ├── knowledge_graph/ # Neo4j client, entity extraction, graph builder
│   ├── retrieval/       # Vector, graph, web, and hybrid search
│   ├── generation/      # LLM client, prompts, answer synthesis
│   └── api/             # FastAPI routes
│       └── routes/      # Ingestion and query endpoints
├── tests/               # Test suite
├── pyproject.toml       # Python dependencies
├── Dockerfile           # Container configuration
└── .env.example         # Environment variables template
```

## Setup

### Prerequisites

- Python 3.11+
- Neo4j 5.x
- Ollama (for local LLM)
- FFmpeg (for audio/video)
- Tesseract (for OCR)

### Installation

1. Clone and navigate to the ai_service directory:
   ```bash
   cd ai_service
   ```

2. Create a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Linux/Mac
   # or
   .venv\Scripts\activate     # Windows
   ```

3. Install dependencies:
   ```bash
   pip install -e .
   ```

4. Copy and configure environment:
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

5. Start Neo4j:
   ```bash
   docker-compose up neo4j -d
   ```

6. Pull Ollama models:
   ```bash
   ollama pull llama3
   ollama pull nomic-embed-text
   ```

### Running

```bash
# Development
uvicorn src.api.main:app --reload

# Production
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## API Endpoints

### Ingestion

- `POST /api/process` - Asynchronously enqueue a Convex-hosted document for processing; returns a `jobId` that you can poll and may respond with `503` when the queue is full.
- `POST /api/process-url` - Enqueue a URL (web page or YouTube) for background processing.
- `POST /api/process-file` - Process an uploaded file directly (sync, for testing).
- `GET /api/status/{document_id}` - Get document metadata and chunk/entity counts.
- `GET /api/jobs/{jobId}` - Poll the asynchronous job state returned by `/api/process`.
- `GET /api/supported-types` - List supported file types

All `/api/process` responses include a `jobId` and `status`; poll `GET /api/jobs/{jobId}` until the job transitions to `completed` or `failed`, and be prepared for a `503` when the queue depth exceeds `INGESTION_QUEUE_SIZE`.

### Query

- `POST /query/ask` - Ask question and get answer with citations
- `POST /query/ask-stream` - Streaming answer generation
- `POST /query/search` - Search without answer generation
- `POST /query/entity-search` - Entity-based search
- `GET /query/citation/{chunk_id}` - Get citation context

### Health

- `GET /` - Service info
- `GET /health` - Health check
- `GET /config` - Configuration info

## Example Usage

### Process a PDF

```python
import httpx

async with httpx.AsyncClient() as client:
    with open("document.pdf", "rb") as f:
        response = await client.post(
            "http://localhost:8000/ingest/process-file",
            files={"file": f}
        )
    print(response.json())
```

### Ask a Question

```python
import httpx

async with httpx.AsyncClient() as client:
    response = await client.post(
        "http://localhost:8000/query/ask",
        json={
            "question": "What is the main topic of the document?",
            "use_web_search": True
        }
    )
    result = response.json()
    print(f"Answer: {result['answer']}")
    for citation in result['citations']:
        print(f"  [{citation['index']}] Page {citation['page_number']}")
```

## Configuration

Key environment variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `NEO4J_URI` | Neo4j connection URI | `bolt://localhost:7687` |
| `NEO4J_USER` | Neo4j username | `neo4j` |
| `NEO4J_PASSWORD` | Neo4j password | `password` |
| `OLLAMA_HOST` | Ollama server URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | LLM model name | `llama3` |
| `EMBEDDING_MODEL` | Sentence transformer model | `all-MiniLM-L6-v2` |
| `TAVILY_API_KEY` | Tavily API key for web search | (optional) |
| `INGESTION_QUEUE_WORKERS` | Number of background ingestion workers | `2` |
| `INGESTION_QUEUE_SIZE` | Maximum queued ingestion jobs before rejecting with `503` | `100` |

## Development

### Running Tests

```bash
pytest tests/ -v
```

For focused verification of the async ingestion plumbing, run from the `ai_service` directory:

```bash
pytest ../tests/test_api/test_ingest_routes.py tests/test_services.py
```

### Code Style

```bash
ruff check .
ruff format .
```

### Type Checking

```bash
mypy src/
```

## License

MIT
