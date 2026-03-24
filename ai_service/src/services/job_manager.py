"""
Job tracking and management system for async document processing.
Provides progress tracking, status updates, and job queue management.
"""

import asyncio
import logging
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable, Optional

# from ..services.convex_client import convex_client
from ..api.dependencies import get_convex_client

logger = logging.getLogger(__name__)


class JobStatus(str, Enum):
    """Job processing status."""

    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobStep(str, Enum):
    """Processing steps for tracking progress."""

    DOWNLOADING = "downloading"
    PARSING = "parsing"
    CHUNKING = "chunking"
    EMBEDDING = "embedding"
    ENTITY_EXTRACTION = "entity_extraction"
    GRAPH_BUILDING = "graph_building"
    INDEXING = "indexing"
    FINALIZING = "finalizing"


@dataclass
class JobProgress:
    """Progress information for a processing step."""

    step: JobStep
    progress: float  # 0-100
    message: str = ""
    started_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None

    @property
    def duration_seconds(self) -> float:
        end = self.completed_at or datetime.now()
        return (end - self.started_at).total_seconds()


@dataclass
class Job:
    """Represents a processing job."""

    id: str
    document_id: str
    status: JobStatus = JobStatus.PENDING
    current_step: Optional[JobStep] = None
    progress: float = 0.0
    message: str = ""

    # Tracking
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Step history
    step_history: list[JobProgress] = field(default_factory=list)

    # Results and errors
    result: Optional[dict] = None
    error: Optional[str] = None
    error_details: Optional[dict] = None

    # Retry tracking
    attempt: int = 1
    max_attempts: int = 3

    @property
    def duration_seconds(self) -> Optional[float]:
        if not self.started_at:
            return None
        end = self.completed_at or datetime.now()
        return (end - self.started_at).total_seconds()

    @property
    def can_retry(self) -> bool:
        return self.attempt < self.max_attempts and self.status == JobStatus.FAILED

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "id": self.id,
            "document_id": self.document_id,
            "status": self.status.value,
            "current_step": self.current_step.value if self.current_step else None,
            "progress": self.progress,
            "message": self.message,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds,
            "attempt": self.attempt,
            "error": self.error,
        }


class JobManager:
    """
    Manages async processing jobs with progress tracking.
    Supports in-memory tracking and Convex synchronization.
    """

    # Step weights for overall progress calculation
    STEP_WEIGHTS = {
        JobStep.DOWNLOADING: 5,
        JobStep.PARSING: 20,
        JobStep.CHUNKING: 10,
        JobStep.EMBEDDING: 25,
        JobStep.ENTITY_EXTRACTION: 20,
        JobStep.GRAPH_BUILDING: 15,
        JobStep.INDEXING: 3,
        JobStep.FINALIZING: 2,
    }

    def __init__(self, sync_to_convex: bool = True):
        """
        Initialize job manager.

        Args:
            sync_to_convex: Whether to sync progress to Convex
        """
        self.sync_to_convex = sync_to_convex
        self._jobs: dict[str, Job] = {}
        self._document_jobs: dict[str, list[str]] = defaultdict(list)
        self._listeners: dict[str, list[Callable]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def create_job(self, document_id: str, max_attempts: int = 3) -> Job:
        """
        Create a new processing job.

        Args:
            document_id: Convex document ID
            max_attempts: Maximum retry attempts

        Returns:
            Created Job
        """
        job_id = str(uuid.uuid4())
        job = Job(id=job_id, document_id=document_id, max_attempts=max_attempts)

        async with self._lock:
            self._jobs[job_id] = job
            self._document_jobs[document_id].append(job_id)

        logger.info(f"Created job {job_id} for document {document_id}")
        return job

    async def get_job(self, job_id: str) -> Optional[Job]:
        """Get a job by ID."""
        return self._jobs.get(job_id)

    async def get_jobs_for_document(self, document_id: str) -> list[Job]:
        """Get all jobs for a document."""
        job_ids = self._document_jobs.get(document_id, [])
        return [self._jobs[jid] for jid in job_ids if jid in self._jobs]

    async def enqueue_job(self, job_id: str, message: str = "Queued for processing") -> bool:
        """Mark a job as queued before a worker starts processing it."""
        job = self._jobs.get(job_id)
        if not job:
            return False

        job.status = JobStatus.QUEUED
        job.message = message
        await self._notify_listeners(job_id, "queued", job)
        return True

    async def start_job(self, job_id: str) -> bool:
        """Mark a job as started."""
        job = self._jobs.get(job_id)
        if not job:
            return False

        job.status = JobStatus.RUNNING
        job.started_at = datetime.now()

        if self.sync_to_convex:
            convex_client = get_convex_client()
            await convex_client.update_document_status(job.document_id, "processing")

        await self._notify_listeners(job_id, "started", job)
        return True

    async def update_progress(
        self, job_id: str, step: JobStep, step_progress: float, message: str = ""
    ) -> bool:
        """
        Update job progress for a specific step.

        Args:
            job_id: Job ID
            step: Current processing step
            step_progress: Progress within the step (0-100)
            message: Status message

        Returns:
            True if successful
        """
        job = self._jobs.get(job_id)
        if not job:
            return False

        # Calculate overall progress based on step weights
        completed_weight = sum(
            self.STEP_WEIGHTS.get(s, 0)
            for s in JobStep
            if list(JobStep).index(s) < list(JobStep).index(step)
        )
        current_weight = self.STEP_WEIGHTS.get(step, 0)
        total_weight = sum(self.STEP_WEIGHTS.values())

        overall_progress = (
            (completed_weight + (current_weight * step_progress / 100)) / total_weight * 100
        )

        job.current_step = step
        job.progress = overall_progress
        job.message = message

        # Update step history
        if not job.step_history or job.step_history[-1].step != step:
            if job.step_history:
                job.step_history[-1].completed_at = datetime.now()
            job.step_history.append(JobProgress(step=step, progress=step_progress, message=message))
        else:
            job.step_history[-1].message = message
            job.step_history[-1].progress = step_progress

        # Sync to Convex
        if self.sync_to_convex:
            convex_client = get_convex_client()
            await convex_client.update_job_progress(
                job.document_id, step.value, overall_progress, message
            )

        await self._notify_listeners(job_id, "progress", job)
        return True

    async def complete_job(self, job_id: str, result: Optional[dict] = None) -> bool:
        """Mark a job as completed successfully."""
        job = self._jobs.get(job_id)
        if not job:
            return False

        job.status = JobStatus.COMPLETED
        job.completed_at = datetime.now()
        job.progress = 100.0
        job.result = result
        job.message = "Processing completed successfully"

        if job.step_history:
            job.step_history[-1].completed_at = datetime.now()

        if self.sync_to_convex:
            convex_client = get_convex_client()
            await convex_client.update_document_status(
                job.document_id, "completed", metadata=result
            )

        duration_seconds = job.duration_seconds
        if duration_seconds is None:
            logger.info("Job %s completed", job_id)
        else:
            logger.info("Job %s completed in %.2fs", job_id, duration_seconds)
        await self._notify_listeners(job_id, "completed", job)
        return True

    async def fail_job(
        self, job_id: str, error: str, error_details: Optional[dict] = None, retry: bool = True
    ) -> bool:
        """
        Mark a job as failed.

        Args:
            job_id: Job ID
            error: Error message
            error_details: Additional error context
            retry: Whether to attempt retry if possible

        Returns:
            True if successful
        """
        job = self._jobs.get(job_id)
        if not job:
            return False

        job.error = error
        job.error_details = error_details

        if retry and job.can_retry:
            job.attempt += 1
            job.status = JobStatus.PENDING
            job.message = f"Retrying (attempt {job.attempt}/{job.max_attempts})"
            logger.warning(f"Job {job_id} will retry: {error}")
        else:
            job.status = JobStatus.FAILED
            job.completed_at = datetime.now()
            job.message = f"Failed: {error}"
            logger.error(f"Job {job_id} failed: {error}")

            if self.sync_to_convex:
                convex_client = get_convex_client()
                await convex_client.update_document_status(job.document_id, "failed", error=error)

        await self._notify_listeners(job_id, "failed", job)
        return True

    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a pending or running job."""
        job = self._jobs.get(job_id)
        if not job:
            return False

        if job.status in [JobStatus.COMPLETED, JobStatus.FAILED]:
            return False

        job.status = JobStatus.CANCELLED
        job.completed_at = datetime.now()
        job.message = "Job cancelled"

        logger.info(f"Job {job_id} cancelled")
        await self._notify_listeners(job_id, "cancelled", job)
        return True

    def add_listener(self, job_id: str, callback: Callable):
        """Add a progress listener for a job."""
        self._listeners[job_id].append(callback)

    def remove_listener(self, job_id: str, callback: Callable):
        """Remove a progress listener."""
        if callback in self._listeners[job_id]:
            self._listeners[job_id].remove(callback)

    async def _notify_listeners(self, job_id: str, event: str, job: Job):
        """Notify all listeners of a job event."""
        for callback in self._listeners.get(job_id, []):
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(event, job)
                else:
                    callback(event, job)
            except Exception as e:
                logger.error(f"Listener error: {e}")

    async def cleanup_old_jobs(self, max_age_hours: int = 24):
        """Remove completed/failed jobs older than max_age."""
        cutoff = datetime.now()
        jobs_to_remove = []

        for job_id, job in self._jobs.items():
            if job.status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
                if job.completed_at:
                    age_hours = (cutoff - job.completed_at).total_seconds() / 3600
                    if age_hours > max_age_hours:
                        jobs_to_remove.append(job_id)

        async with self._lock:
            for job_id in jobs_to_remove:
                job = self._jobs.pop(job_id, None)
                if job:
                    self._document_jobs[job.document_id].remove(job_id)
                # Clean up listeners
                self._listeners.pop(job_id, None)

        if jobs_to_remove:
            logger.info(f"Cleaned up {len(jobs_to_remove)} old jobs")


# Singleton instance
job_manager = JobManager()
