"""
SAGE AI Service - FastAPI Application Entry Point.

This is the main entry point for the Python AI service.
It provides endpoints for document ingestion, RAG queries,
and knowledge graph operations.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
import sys

from ..config.settings import settings
from ..knowledge_graph.neo4j_client import neo4j_client
from .routes.ingest import router as ingest_router
from .routes.query import router as query_router


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting SAGE AI Service...")

    # Connect to Neo4j
    try:
        await neo4j_client.connect()
        await neo4j_client.initialize_schema()
        logger.info("Neo4j connection established")
    except Exception as e:
        logger.error(f"Failed to connect to Neo4j: {e}")
        # Continue anyway - some endpoints may work without Neo4j

    # Create data directories
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.processed_dir.mkdir(parents=True, exist_ok=True)
    settings.temp_dir.mkdir(parents=True, exist_ok=True)

    logger.info("SAGE AI Service started successfully")

    yield

    # Shutdown
    logger.info("Shutting down SAGE AI Service...")
    await neo4j_client.close()
    logger.info("SAGE AI Service stopped")


# Create FastAPI application
app = FastAPI(
    title="SAGE AI Service",
    description="""
    SAGE (Strategic AI for Goal-Driven Enterprises) AI Service.
    
    Provides multimodal document processing, knowledge graph construction,
    and RAG-based question answering with verifiable citations.
    
    ## Features
    
    - **Document Ingestion**: Process PDFs, images, audio, video, and web content
    - **Knowledge Graph**: Extract entities and relationships, store in Neo4j
    - **Vector Search**: Semantic search using embeddings
    - **Graph Search**: Entity-based retrieval using knowledge graph
    - **Web Search**: Augment with real-time web information
    - **RAG**: Generate answers with citations from all sources
    """,
    version="0.1.0",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(ingest_router)
app.include_router(query_router)


@app.get("/")
async def root():
    """Root endpoint - service info."""
    return {
        "service": "SAGE AI Service",
        "version": "0.1.0",
        "status": "running",
        "endpoints": {"ingestion": "/ingest", "query": "/query", "docs": "/docs"},
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    neo4j_status = "unknown"

    try:
        async with neo4j_client.session() as session:
            await session.run("RETURN 1")
            neo4j_status = "connected"
    except Exception:
        neo4j_status = "disconnected"

    return {
        "status": "healthy",
        "neo4j": neo4j_status,
        "config": {
            "ollama_host": settings.ollama_host,
            "ollama_model": settings.ollama_model,
            "embedding_model": settings.embedding_model,
            "neo4j_uri": settings.neo4j_uri,
            "web_search_enabled": bool(settings.tavily_api_key),
        },
    }


@app.get("/config")
async def get_config():
    """Get non-sensitive configuration."""
    return {
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "embedding_dimensions": settings.embedding_dimensions,
        "vector_search_top_k": settings.vector_search_top_k,
        "graph_search_depth": settings.graph_search_depth,
        "ollama_model": settings.ollama_model,
        "embedding_model": settings.embedding_model,
        "whisper_model": settings.whisper_model,
    }


def run():
    """Run the application with uvicorn."""
    import uvicorn

    uvicorn.run(
        "src.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_debug,
        workers=settings.api_workers,
    )


if __name__ == "__main__":
    run()
