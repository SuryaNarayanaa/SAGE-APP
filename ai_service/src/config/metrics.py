"""
Custom business metrics for SAGE AI Service.
Provides Prometheus metrics for monitoring document processing,
query performance, LLM usage, and system health.
"""

import time
from functools import wraps
from typing import Any, Callable

from prometheus_client import Counter, Gauge, Histogram, Summary

# ============================================================================
# DOCUMENT PROCESSING METRICS
# ============================================================================

# Counter for total documents processed
DOCUMENTS_PROCESSED_TOTAL = Counter(
    "sage_documents_processed_total",
    "Total number of documents processed",
    ["file_type", "status"],
)

# Histogram for document processing time
DOCUMENT_PROCESSING_TIME = Histogram(
    "sage_document_processing_seconds",
    "Time spent processing documents",
    ["file_type"],
    buckets=[0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0],
)

# Gauge for documents currently being processed
DOCUMENTS_IN_PROGRESS = Gauge(
    "sage_documents_in_progress",
    "Number of documents currently being processed",
)

# Counter for chunks created
CHUNKS_CREATED_TOTAL = Counter(
    "sage_chunks_created_total",
    "Total number of chunks created",
    ["file_type"],
)

# Counter for entities extracted
ENTITIES_EXTRACTED_TOTAL = Counter(
    "sage_entities_extracted_total",
    "Total number of entities extracted",
    ["entity_type"],
)

# Gauge for document file sizes
DOCUMENT_SIZE_BYTES = Histogram(
    "sage_document_size_bytes",
    "Size of documents processed in bytes",
    ["file_type"],
    buckets=[1024, 10240, 102400, 1048576, 10485760, 104857600],  # 1KB to 100MB
)


# ============================================================================
# QUERY METRICS
# ============================================================================

# Counter for total queries
QUERIES_TOTAL = Counter(
    "sage_queries_total",
    "Total number of queries",
    ["retrieval_method", "status"],
)

# Histogram for query latency (with percentile buckets)
QUERY_LATENCY = Histogram(
    "sage_query_latency_seconds",
    "Query latency in seconds",
    ["retrieval_method"],
    buckets=[0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 10.0, 30.0],
)

# Summary for query latency percentiles
QUERY_LATENCY_SUMMARY = Summary(
    "sage_query_latency_summary",
    "Query latency summary for percentile calculations",
    ["retrieval_method"],
)

# Histogram for retrieval time
RETRIEVAL_TIME = Histogram(
    "sage_retrieval_time_seconds",
    "Time spent on retrieval phase",
    ["method"],  # vector, graph, web, hybrid
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0],
)

# Histogram for generation time
GENERATION_TIME = Histogram(
    "sage_generation_time_seconds",
    "Time spent on LLM generation phase",
    ["provider"],
    buckets=[0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0],
)

# Counter for chunks retrieved
CHUNKS_RETRIEVED_TOTAL = Counter(
    "sage_chunks_retrieved_total",
    "Total number of chunks retrieved across queries",
    ["retrieval_method"],
)

# Gauge for queries in progress
QUERIES_IN_PROGRESS = Gauge(
    "sage_queries_in_progress",
    "Number of queries currently being processed",
)


# ============================================================================
# LLM METRICS
# ============================================================================

# Counter for LLM requests
LLM_REQUESTS_TOTAL = Counter(
    "sage_llm_requests_total",
    "Total number of LLM API requests",
    ["provider", "model", "status"],
)

# Histogram for LLM request duration
LLM_REQUEST_DURATION = Histogram(
    "sage_llm_request_duration_seconds",
    "LLM API request duration",
    ["provider", "model"],
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0],
)

# Counter for tokens used
LLM_TOKENS_USED = Counter(
    "sage_llm_tokens_total",
    "Total tokens used in LLM requests",
    ["provider", "model", "token_type"],  # prompt, completion
)

# Gauge for estimated LLM costs
LLM_ESTIMATED_COST = Counter(
    "sage_llm_estimated_cost_usd",
    "Estimated LLM API costs in USD",
    ["provider", "model"],
)


# ============================================================================
# DATABASE METRICS
# ============================================================================

# Histogram for Neo4j query duration
NEO4J_QUERY_DURATION = Histogram(
    "sage_neo4j_query_duration_seconds",
    "Neo4j query duration",
    ["operation"],  # read, write, delete
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)

# Counter for Neo4j queries
NEO4J_QUERIES_TOTAL = Counter(
    "sage_neo4j_queries_total",
    "Total Neo4j queries",
    ["operation", "status"],
)

# Gauge for Neo4j connection pool
NEO4J_CONNECTIONS = Gauge(
    "sage_neo4j_connections",
    "Neo4j connection pool status",
    ["state"],  # active, idle
)


# ============================================================================
# API METRICS
# ============================================================================

# Counter for API requests by endpoint
API_REQUESTS_TOTAL = Counter(
    "sage_api_requests_total",
    "Total API requests",
    ["method", "endpoint", "status_code"],
)

# Histogram for API request duration
API_REQUEST_DURATION = Histogram(
    "sage_api_request_duration_seconds",
    "API request duration",
    ["method", "endpoint"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
)

# Counter for API errors
API_ERRORS_TOTAL = Counter(
    "sage_api_errors_total",
    "Total API errors",
    ["endpoint", "error_type"],
)

# Counter for rate limit hits
RATE_LIMIT_HITS = Counter(
    "sage_rate_limit_hits_total",
    "Number of rate limit hits",
    ["client_id", "endpoint"],
)


# ============================================================================
# CACHE METRICS
# ============================================================================

# Counter for cache operations
CACHE_OPERATIONS = Counter(
    "sage_cache_operations_total",
    "Total cache operations",
    ["cache_type", "operation", "status"],  # hit, miss, set, delete
)

# Gauge for cache size
CACHE_SIZE = Gauge(
    "sage_cache_size_bytes",
    "Current cache size in bytes",
    ["cache_type"],
)

# Gauge for cache item count
CACHE_ITEMS = Gauge(
    "sage_cache_items_total",
    "Number of items in cache",
    ["cache_type"],
)


# ============================================================================
# SYSTEM HEALTH METRICS
# ============================================================================

# Gauge for service health status
SERVICE_HEALTH = Gauge(
    "sage_service_health",
    "Service health status (1=healthy, 0=unhealthy)",
    ["component"],  # neo4j, llm, cache
)

# Gauge for disk usage
DISK_USAGE_BYTES = Gauge(
    "sage_disk_usage_bytes",
    "Disk usage in bytes",
    ["path"],  # uploads, temp, processed
)

# Counter for background jobs
BACKGROUND_JOBS = Counter(
    "sage_background_jobs_total",
    "Total background jobs",
    ["job_type", "status"],
)

# Gauge for job queue size
JOB_QUEUE_SIZE = Gauge(
    "sage_job_queue_size",
    "Number of jobs in queue",
    ["status"],  # pending, running
)

INGESTION_QUEUE_DEPTH = Gauge(
    "sage_ingestion_queue_depth",
    "Current depth of the ingestion queue",
    [],
)

INGESTION_QUEUE_WORKERS = Gauge(
    "sage_ingestion_queue_workers_total",
    "Number of background ingestion workers",
    [],
)


# ============================================================================
# HELPER FUNCTIONS AND DECORATORS
# ============================================================================


def track_document_processing(file_type: str):
    """
    Decorator to track document processing metrics.

    Args:
        file_type: Type of document being processed

    Usage:
        @track_document_processing("pdf")
        async def process_pdf(file_path: str):
            ...
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            DOCUMENTS_IN_PROGRESS.inc()
            start_time = time.time()

            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time

                DOCUMENTS_PROCESSED_TOTAL.labels(file_type=file_type, status="success").inc()
                DOCUMENT_PROCESSING_TIME.labels(file_type=file_type).observe(duration)

                return result
            except Exception:
                DOCUMENTS_PROCESSED_TOTAL.labels(file_type=file_type, status="error").inc()
                raise
            finally:
                DOCUMENTS_IN_PROGRESS.dec()

        return wrapper

    return decorator


def track_query(retrieval_method: str = "hybrid"):
    """
    Decorator to track query metrics.

    Args:
        retrieval_method: The retrieval method used

    Usage:
        @track_query("hybrid")
        async def run_query(question: str):
            ...
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            QUERIES_IN_PROGRESS.inc()
            start_time = time.time()

            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time

                QUERIES_TOTAL.labels(retrieval_method=retrieval_method, status="success").inc()
                QUERY_LATENCY.labels(retrieval_method=retrieval_method).observe(duration)
                QUERY_LATENCY_SUMMARY.labels(retrieval_method=retrieval_method).observe(duration)

                return result
            except Exception:
                QUERIES_TOTAL.labels(retrieval_method=retrieval_method, status="error").inc()
                raise
            finally:
                QUERIES_IN_PROGRESS.dec()

        return wrapper

    return decorator


def track_llm_request(provider: str, model: str):
    """
    Decorator to track LLM request metrics.

    Args:
        provider: LLM provider name
        model: Model name

    Usage:
        @track_llm_request("openrouter", "gpt-4")
        async def call_llm(prompt: str):
            ...
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            start_time = time.time()

            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time

                LLM_REQUESTS_TOTAL.labels(provider=provider, model=model, status="success").inc()
                LLM_REQUEST_DURATION.labels(provider=provider, model=model).observe(duration)

                return result
            except Exception:
                LLM_REQUESTS_TOTAL.labels(provider=provider, model=model, status="error").inc()
                raise

        return wrapper

    return decorator


def track_neo4j_query(operation: str = "read"):
    """
    Decorator to track Neo4j query metrics.

    Args:
        operation: Type of database operation

    Usage:
        @track_neo4j_query("write")
        async def store_chunks(chunks: list):
            ...
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            start_time = time.time()

            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time

                NEO4J_QUERIES_TOTAL.labels(operation=operation, status="success").inc()
                NEO4J_QUERY_DURATION.labels(operation=operation).observe(duration)

                return result
            except Exception:
                NEO4J_QUERIES_TOTAL.labels(operation=operation, status="error").inc()
                raise

        return wrapper

    return decorator


class MetricsCollector:
    """
    Central metrics collector for recording metrics.

    Provides a convenient interface for recording metrics
    throughout the application.
    """

    @staticmethod
    def record_document_processed(
        file_type: str,
        status: str,
        processing_time: float,
        file_size: int,
        chunk_count: int = 0,
        entity_count: int = 0,
    ) -> None:
        """Record document processing metrics."""
        DOCUMENTS_PROCESSED_TOTAL.labels(file_type=file_type, status=status).inc()
        DOCUMENT_PROCESSING_TIME.labels(file_type=file_type).observe(processing_time)
        DOCUMENT_SIZE_BYTES.labels(file_type=file_type).observe(file_size)
        CHUNKS_CREATED_TOTAL.labels(file_type=file_type).inc(chunk_count)

    @staticmethod
    def record_entity_extracted(entity_type: str, count: int = 1) -> None:
        """Record entity extraction metrics."""
        ENTITIES_EXTRACTED_TOTAL.labels(entity_type=entity_type).inc(count)

    @staticmethod
    def record_query(
        retrieval_method: str,
        status: str,
        total_time: float,
        retrieval_time: float,
        generation_time: float,
        chunks_retrieved: int,
    ) -> None:
        """Record query metrics."""
        QUERIES_TOTAL.labels(retrieval_method=retrieval_method, status=status).inc()
        QUERY_LATENCY.labels(retrieval_method=retrieval_method).observe(total_time)
        QUERY_LATENCY_SUMMARY.labels(retrieval_method=retrieval_method).observe(total_time)
        RETRIEVAL_TIME.labels(method=retrieval_method).observe(retrieval_time)
        CHUNKS_RETRIEVED_TOTAL.labels(retrieval_method=retrieval_method).inc(chunks_retrieved)

    @staticmethod
    def record_llm_usage(
        provider: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        duration: float,
        estimated_cost: float = 0.0,
    ) -> None:
        """Record LLM usage metrics."""
        LLM_REQUESTS_TOTAL.labels(provider=provider, model=model, status="success").inc()
        LLM_REQUEST_DURATION.labels(provider=provider, model=model).observe(duration)
        LLM_TOKENS_USED.labels(provider=provider, model=model, token_type="prompt").inc(
            prompt_tokens
        )
        LLM_TOKENS_USED.labels(provider=provider, model=model, token_type="completion").inc(
            completion_tokens
        )
        GENERATION_TIME.labels(provider=provider).observe(duration)

        if estimated_cost > 0:
            LLM_ESTIMATED_COST.labels(provider=provider, model=model).inc(estimated_cost)

    @staticmethod
    def record_api_request(
        method: str,
        endpoint: str,
        status_code: int,
        duration: float,
    ) -> None:
        """Record API request metrics."""
        API_REQUESTS_TOTAL.labels(
            method=method, endpoint=endpoint, status_code=str(status_code)
        ).inc()
        API_REQUEST_DURATION.labels(method=method, endpoint=endpoint).observe(duration)

        if status_code >= 400:
            error_type = "client_error" if status_code < 500 else "server_error"
            API_ERRORS_TOTAL.labels(endpoint=endpoint, error_type=error_type).inc()

    @staticmethod
    def record_cache_operation(
        cache_type: str,
        operation: str,
        hit: bool = True,
    ) -> None:
        """Record cache operation metrics."""
        status = "hit" if hit else "miss"
        CACHE_OPERATIONS.labels(cache_type=cache_type, operation=operation, status=status).inc()

    @staticmethod
    def update_service_health(component: str, is_healthy: bool) -> None:
        """Update service health status."""
        SERVICE_HEALTH.labels(component=component).set(1 if is_healthy else 0)

    @staticmethod
    def update_job_queue_size(pending: int, running: int) -> None:
        """Update job queue metrics."""
        JOB_QUEUE_SIZE.labels(status="pending").set(pending)
        JOB_QUEUE_SIZE.labels(status="running").set(running)

    @staticmethod
    def update_ingestion_queue(depth: int, workers: int) -> None:
        """Update ingestion queue metrics."""
        INGESTION_QUEUE_DEPTH.set(depth)
        INGESTION_QUEUE_WORKERS.set(workers)

    @staticmethod
    def record_rate_limit_hit(client_id: str, endpoint: str) -> None:
        """Record rate limit hit."""
        RATE_LIMIT_HITS.labels(client_id=client_id, endpoint=endpoint).inc()


# Global metrics collector instance
metrics = MetricsCollector()
