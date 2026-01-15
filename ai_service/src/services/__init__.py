"""
SAGE Services Module.
Provides integration with external services (Convex, job management, pipeline).
"""

from .convex_client import (
    ConvexClient,
    ConvexDocument,
    ConvexChunk,
    convex_client,
)
from .job_manager import (
    JobStatus,
    JobStep,
    JobProgress,
    Job,
    JobManager,
    job_manager,
)
from .pipeline import (
    PipelineResult,
    IngestionPipeline,
    ingestion_pipeline,
)

__all__ = [
    # Convex
    "ConvexClient",
    "ConvexDocument",
    "ConvexChunk",
    "convex_client",
    # Job Manager
    "JobStatus",
    "JobStep",
    "JobProgress",
    "Job",
    "JobManager",
    "job_manager",
    # Pipeline
    "PipelineResult",
    "IngestionPipeline",
    "ingestion_pipeline",
]
