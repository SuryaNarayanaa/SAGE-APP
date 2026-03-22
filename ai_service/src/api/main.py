"""
SAGE AI Service - FastAPI Application Entry Point.

This is the main entry point for the Python AI service.
It provides endpoints for document ingestion, RAG queries,
knowledge graph operations, conversation management, and more.
"""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

# Import structured logging and observability
from ..config.logging import get_logger, setup_logging
from ..config.settings import settings
from ..ingestion.orchestrator import IngestionOrchestrator
from ..knowledge_graph.neo4j_client import neo4j_client
from ..middleware.observability import (
    AuditLogMiddleware,
    ObservabilityMiddleware,
    SecurityHeadersMiddleware,
)
from ..middleware.auth import APIKeyAuthMiddleware, get_request_user_context
from ..middleware.rate_limit import (
    RateLimitMiddleware,
    RequestValidationMiddleware,
    rate_limiter,
)
from ..services.convex_client import ConvexClient
from ..services.ingestion_queue import ingestion_queue
from ..utils.cache import cache_manager
from .dependencies import init_dependencies
from .routes.batch import router as batch_router
from .routes.gdpr import router as gdpr_router
from .routes.graph import router as graph_router

# Import all routers
from .routes.ingest import router as ingest_router
from .routes.llm import router as llm_router
from .routes.notifications import router as notifications_router
from .routes.query import router as query_router

# Configure structured logging (JSON in production, text in development)
setup_logging(
    level="DEBUG" if settings.api_debug else "INFO",
    format_type="text" if settings.api_debug else "json",
    include_traceback=True,
    redact_sensitive=True,
)
logger = get_logger(__name__)


async def check_ollama_connection() -> bool:
    """Check if Ollama is available."""
    try:
        from ..generation.llm_client import llm_client

        return await llm_client.is_available()
    except Exception:
        return False


async def check_llm_providers() -> dict:
    """Check status of all LLM providers."""
    try:
        from ..generation.llm_client import llm_client

        return await llm_client.get_provider_status()
    except Exception:
        return {"gemini": {"available": False}, "ollama": {"available": False}, "primary": None}


async def preload_models() -> None:
    """Preload models for faster cold starts."""
    try:
        logger.info("Preloading embedding model...")
        from ..processing.embeddings import embedding_generator

        _ = embedding_generator.model  # Triggers lazy load
        logger.info("Embedding model loaded")
    except Exception as e:
        logger.warning(f"Model preloading failed: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager."""
    # ==================== STARTUP ====================
    logger.info("=" * 50)
    logger.info("Starting SAGE AI Service...")
    logger.info("=" * 50)

    # Initialize dependencies
    convex_client = ConvexClient()
    # orchestrator singleton is still in module, but we should verify.
    # Actually orchestrator.py still has `orchestrator = IngestionOrchestrator()`.
    # I should use that one or create new? The task is "Refactor Singletons".
    # I should remove the singleton from orchestrator.py too.
    # But for now I'll create a new instance here.
    orchestrator = IngestionOrchestrator()

    init_dependencies(convex_client, neo4j_client, orchestrator)

    try:
        await neo4j_client.connect()
        await neo4j_client.initialize_schema()
        logger.info("✓ Neo4j connection established")
    except Exception as e:
        logger.warning(f"✗ Neo4j connection failed: {e}")

    # Check LLM providers (OpenRouter primary, Gemini fallback 1, Ollama fallback 2)
    llm_status = await check_llm_providers()
    if llm_status.get("primary") == "openrouter":
        logger.info(f"✓ OpenRouter LLM available (model: {llm_status['openrouter'].get('model')})")
    elif llm_status.get("primary") == "gemini":
        logger.info(
            f"✓ Gemini LLM available as fallback (model: {llm_status['gemini'].get('model')})"
        )
        logger.warning("✗ OpenRouter not available, using Gemini fallback")
    elif llm_status.get("primary") == "ollama":
        logger.info(
            f"✓ Ollama LLM available as fallback (model: {llm_status['ollama'].get('model')})"
        )
        logger.warning("✗ OpenRouter and Gemini not available, using Ollama fallback")
    else:
        logger.warning("✗ No LLM provider available")

    # Create data directories
    for dir_path in [settings.upload_dir, settings.processed_dir, settings.temp_dir]:
        dir_path.mkdir(parents=True, exist_ok=True)
    logger.info("✓ Data directories created")

    # Start cache cleanup task
    await cache_manager.start_cleanup_task()
    logger.info("✓ Cache manager started")

    await ingestion_queue.start()
    logger.info("✓ Ingestion queue started")

    # Preload models (optional, for faster first request)
    if not settings.api_debug:
        asyncio.create_task(preload_models())

    logger.info("=" * 50)
    logger.info("SAGE AI Service started successfully")
    logger.info(f"  - API: http://{settings.api_host}:{settings.api_port}")
    logger.info(f"  - Docs: http://{settings.api_host}:{settings.api_port}/docs")
    logger.info("=" * 50)

    yield

    # ==================== SHUTDOWN ====================
    logger.info("Shutting down SAGE AI Service...")

    # Stop cache cleanup
    await cache_manager.stop_cleanup_task()
    await ingestion_queue.stop()

    # Close connections
    await neo4j_client.close()
    await convex_client.close()

    logger.info("SAGE AI Service stopped")


# Create FastAPI application
app = FastAPI(
    title="SAGE AI Service",
    description="""
# SAGE AI Service

**Strategic AI for Goal-Driven Enterprises** - Multimodal Graph RAG System

## Features

### Document Ingestion
- **PDF**: Text extraction, table detection, OCR for scanned documents
- **Images**: OCR text extraction using Tesseract
- **Audio/Video**: Transcription with timestamps using Whisper
- **YouTube**: Video download and transcription
- **Web Pages**: Content extraction and parsing

### Knowledge Graph
- **Entity Extraction**: Named entities (people, organizations, locations, etc.)
- **Relationship Detection**: Connections between entities
- **Graph Storage**: Neo4j with vector and fulltext indexes
- **Visualization**: Force-directed graph data for frontend

### Retrieval
- **Vector Search**: Semantic similarity using embeddings
- **Graph Search**: Entity-based traversal
- **Web Search**: Real-time augmentation with Tavily
- **Hybrid**: Combined ranking from all sources
- **Query Expansion**: Alternative query generation
- **Re-ranking**: Cross-encoder relevance scoring

### Generation
- **RAG Answers**: Cited responses from retrieved context
- **Streaming**: Real-time response streaming
- **Conversations**: Multi-turn chat with history
- **Summarization**: Automatic document summaries

### Operations
- **Batch Processing**: Process multiple documents
- **Job Tracking**: Progress monitoring and status updates
- **Caching**: Embedding and query result caching
- **Rate Limiting**: API protection
    """,
    version="0.2.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)


# ==================== MONITORING ====================

Instrumentator().instrument(app).expose(app)


# ==================== MIDDLEWARE ====================

# Security headers (first in response processing, last in middleware stack order)
app.add_middleware(SecurityHeadersMiddleware)

# Audit logging for sensitive operations
app.add_middleware(AuditLogMiddleware)

# Request validation
app.add_middleware(RequestValidationMiddleware)

# Observability (request ID, structured logging, metrics)
# Replaces basic RequestLoggingMiddleware with production-grade observability
app.add_middleware(ObservabilityMiddleware)

# API-key auth when enabled. Added after observability so request context is available
# before route handlers while still allowing public endpoints when disabled.
app.add_middleware(APIKeyAuthMiddleware)

# Rate limiting
app.add_middleware(RateLimitMiddleware, limiter=rate_limiter)

# CORS - configure appropriately for production
# MUST be added last to be the outermost middleware, ensuring it handles
# responses from other middlewares (like rate limiting)
origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
# Add common local development origins if not present
dev_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
for do in dev_origins:
    if do not in origins and settings.api_debug:
        origins.append(do)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins
    if not settings.api_debug
    else ["*"]
    if settings.cors_origins == "*"
    else origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=[
        "X-Request-ID",
        "X-Response-Time-Ms",
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "X-RateLimit-Reset",
    ],
)


# ==================== ERROR HANDLERS ====================


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Global exception handler for unhandled errors."""
    logger.exception(f"Unhandled error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.api_debug else "An unexpected error occurred",
        },
    )


# ==================== ROUTERS ====================

app.include_router(ingest_router)
app.include_router(query_router)
app.include_router(graph_router)
app.include_router(batch_router)
app.include_router(notifications_router)
app.include_router(llm_router)
app.include_router(gdpr_router)


# ==================== CORE ENDPOINTS ====================


@app.get("/", tags=["system"])
async def root() -> dict[str, Any]:
    """Root endpoint - service info and available endpoints."""
    return {
        "service": "SAGE AI Service",
        "version": "0.2.0",
        "status": "running",
        "endpoints": {
            "ingestion": "/api",
            "query": "/query",
            "graph": "/graph",
            "batch": "/batch",
            "chat": "/batch/chat",
            "docs": "/docs",
        },
    }


@app.get("/health", tags=["system"])
async def health_check() -> dict[str, Any]:
    """
    Comprehensive health check endpoint.

    Checks connectivity to all dependent services and data consistency.
    """
    health = {"status": "healthy", "services": {}}

    # Check Neo4j
    try:
        async with neo4j_client.session() as session:
            await session.run("RETURN 1")
        health["services"]["neo4j"] = {"status": "connected"}

        # Run data consistency check
        try:
            consistency_report = await neo4j_client.get_data_consistency_report()
            health["data_consistency"] = consistency_report
            if not consistency_report.get("is_consistent", True):
                health["status"] = "degraded"
                health["warnings"] = health.get("warnings", [])
                health["warnings"].append("Data consistency issues detected - run cleanup")
        except Exception as e:
            logger.warning(f"Data consistency check failed: {e}")
            health["data_consistency"] = {"status": "check_failed", "error": str(e)}

    except Exception as e:
        health["services"]["neo4j"] = {"status": "disconnected", "error": str(e)}
        health["status"] = "degraded"

    # Check LLM providers (Gemini primary, Ollama fallback)
    llm_status = await check_llm_providers()
    health["services"]["llm"] = llm_status
    if not llm_status.get("primary"):
        health["status"] = "degraded"

    # Cache stats
    health["cache"] = cache_manager.get_stats()

    # Configuration (non-sensitive)
    health["config"] = {
        "gemini_model": settings.gemini_model,
        "ollama_host": settings.ollama_host,
        "ollama_model": settings.ollama_model,
        "embedding_model": settings.embedding_model,
        "neo4j_uri": settings.neo4j_uri,
        "web_search_enabled": bool(settings.tavily_api_key),
    }

    return health


@app.get("/config", tags=["system"])
async def get_config() -> dict[str, Any]:
    """Get non-sensitive configuration values."""
    return {
        "chunking": {
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "min_chunk_size": settings.min_chunk_size,
        },
        "embedding": {
            "model": settings.embedding_model,
            "dimensions": settings.embedding_dimensions,
        },
        "retrieval": {
            "vector_top_k": settings.vector_search_top_k,
            "graph_depth": settings.graph_search_depth,
            "hybrid_weights": {
                "lexical": settings.hybrid_weight_lexical,
                "vector": settings.hybrid_weight_vector,
                "graph": settings.hybrid_weight_graph,
                "web": settings.hybrid_weight_web,
            },
        },
        "generation": {
            "ollama_model": settings.ollama_model,
            "whisper_model": settings.whisper_model,
        },
    }


@app.get("/stats", tags=["system"])
async def get_stats() -> dict[str, Any]:
    """Get service statistics."""
    from ..services.job_manager import job_manager

    # Get job stats
    jobs = list(job_manager._jobs.values())
    job_stats = {
        "total": len(jobs),
        "pending": sum(1 for j in jobs if j.status.value == "pending"),
        "queued": sum(1 for j in jobs if j.status.value == "queued"),
        "running": sum(1 for j in jobs if j.status.value == "running"),
        "completed": sum(1 for j in jobs if j.status.value == "completed"),
        "failed": sum(1 for j in jobs if j.status.value == "failed"),
    }

    # Get cache stats
    cache_stats = cache_manager.get_stats()

    return {
        "jobs": job_stats,
        "queue": {
            "depth": ingestion_queue.size,
            "workers": settings.ingestion_queue_workers,
        },
        "cache": cache_stats,
    }


@app.get("/workspace/stats", tags=["system"])
async def get_workspace_stats(request: Request, user_id: str | None = None) -> dict[str, Any]:
    """
    Get comprehensive workspace statistics.

    Provides counts and metrics for documents, queries, entities,
    and other workspace data for the dashboard.
    """
    try:
        auth_user = get_request_user_context(request)
        effective_user_id = auth_user.user_id if auth_user else user_id
        stats = {
            "documents": {
                "total": 0,
                "by_status": {},
                "by_type": {},
            },
            "entities": {
                "total": 0,
                "by_type": {},
            },
            "chunks": {
                "total": 0,
            },
            "queries": {
                "total": 0,
            },
            "relationships": {
                "total": 0,
            },
        }

        # Get document stats from Neo4j
        try:
            async with neo4j_client.session() as session:
                scope_all_documents = not effective_user_id or effective_user_id == "anonymous"
                # Document counts by status
                where_clause = ""
                params = {}
                if not scope_all_documents:
                    where_clause = "WHERE d.user_id = $user_id"
                    params["user_id"] = effective_user_id

                doc_query = f"""
                MATCH (d:SourceDocument)
                {where_clause}
                RETURN d.id as document_id, d.status as status, d.file_type as file_type
                """
                result = await session.run(doc_query, **params)
                total_docs = 0
                by_status = {}
                by_type = {}
                document_ids: list[str] = []
                async for record in result:
                    status = record["status"] or "unknown"
                    file_type = record["file_type"] or "unknown"
                    total_docs += 1
                    by_status[status] = by_status.get(status, 0) + 1
                    by_type[file_type] = by_type.get(file_type, 0) + 1
                    document_ids.append(record["document_id"])

                stats["documents"]["total"] = total_docs
                stats["documents"]["by_status"] = by_status
                stats["documents"]["by_type"] = by_type

                # Entity counts by type
                entity_query = """
                MATCH (e:Entity)
                WHERE $document_ids IS NULL OR e.source_document_id IN $document_ids
                RETURN e.entity_type as type, count(e) as count
                """
                result = await session.run(
                    entity_query,
                    document_ids=None if scope_all_documents else document_ids,
                )
                total_entities = 0
                by_type = {}
                async for record in result:
                    count = record["count"]
                    entity_type = record["type"] or "OTHER"
                    total_entities += count
                    by_type[entity_type] = count

                stats["entities"]["total"] = total_entities
                stats["entities"]["by_type"] = by_type

                # Chunk count
                chunk_query = """
                MATCH (c:ContentChunk)
                WHERE $document_ids IS NULL OR c.document_id IN $document_ids
                RETURN count(c) as count
                """
                result = await session.run(
                    chunk_query,
                    document_ids=None if scope_all_documents else document_ids,
                )
                record = await result.single()
                stats["chunks"]["total"] = record["count"] if record else 0

                # Relationship count
                rel_query = """
                MATCH (c:ContentChunk)-[r]-()
                WHERE $document_ids IS NULL OR c.document_id IN $document_ids
                RETURN count(DISTINCT r) as count
                """
                result = await session.run(
                    rel_query,
                    document_ids=None if scope_all_documents else document_ids,
                )
                record = await result.single()
                stats["relationships"]["total"] = record["count"] if record else 0

        except Exception as e:
            logger.warning(f"Failed to get Neo4j stats: {e}")

        # Get query count (from cache or job manager as proxy)
        from ..services.job_manager import job_manager

        query_jobs = [j for j in job_manager._jobs.values() if "query" in j.job_type.lower()]
        stats["queries"]["total"] = len(query_jobs)

        return stats

    except Exception as e:
        logger.exception(f"Failed to get workspace stats: {e}")
        return {
            "documents": {"total": 0, "by_status": {}, "by_type": {}},
            "entities": {"total": 0, "by_type": {}},
            "chunks": {"total": 0},
            "queries": {"total": 0},
            "relationships": {"total": 0},
        }


@app.post("/cache/clear", tags=["system"])
async def clear_cache() -> dict[str, str]:
    """Clear all caches."""
    await cache_manager.clear_all()
    return {"message": "All caches cleared"}


@app.post("/maintenance/cleanup", tags=["system"], response_model=None)
async def cleanup_orphaned_data() -> dict[str, Any] | JSONResponse:
    """
    Clean up orphaned data in the knowledge graph.

    This maintenance endpoint removes:
    - Chunks without parent documents
    - Entities without MENTIONS relationships
    - Stale source_document_id and source_chunk_id references

    Should be run periodically or after failed document processing.
    """
    try:
        cleanup_stats = await neo4j_client.cleanup_orphaned_data()
        return {
            "message": "Cleanup completed successfully",
            "stats": cleanup_stats,
            "total_cleaned": sum(cleanup_stats.values()),
        }
    except Exception as e:
        logger.exception(f"Cleanup failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": "Cleanup failed", "detail": str(e)},
        )


@app.get("/maintenance/consistency", tags=["system"], response_model=None)
async def check_data_consistency() -> dict[str, Any] | JSONResponse:
    """
    Check data consistency in the knowledge graph.

    Returns a report of any orphaned or stale data that may need cleanup.
    """
    try:
        report = await neo4j_client.get_data_consistency_report()
        return {
            "is_consistent": report["is_consistent"],
            "report": report,
            "recommendation": (
                "No action needed"
                if report["is_consistent"]
                else "Run POST /maintenance/cleanup to fix issues"
            ),
        }
    except Exception as e:
        logger.exception(f"Consistency check failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": "Consistency check failed", "detail": str(e)},
        )


def run() -> None:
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
