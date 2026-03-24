"""
SAGE Services Module.
Provides integration with external services (Convex, job management, pipeline).
"""

from .convex_client import (
    ConvexChunk,
    ConvexClient,
    ConvexDocument,
)
from .job_manager import (
    Job,
    JobManager,
    JobProgress,
    JobStatus,
    JobStep,
    job_manager,
)
from .ingestion_queue import (
    IngestionQueueService,
    ingestion_queue,
)
from .pipeline import (
    EnhancedIngestionPipeline,
    pipeline,
)

__all__ = [
    # Convex
    "ConvexClient",
    "ConvexDocument",
    "ConvexChunk",
    # Job Manager
    "JobStatus",
    "JobStep",
    "JobProgress",
    "Job",
    "JobManager",
    "job_manager",
    "IngestionQueueService",
    "ingestion_queue",
    # Pipeline
    "EnhancedIngestionPipeline",
    "pipeline",
]
