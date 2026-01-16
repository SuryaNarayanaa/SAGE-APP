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
    EnhancedIngestionPipeline,
    pipeline,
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
    "EnhancedIngestionPipeline",
    "pipeline",
]
