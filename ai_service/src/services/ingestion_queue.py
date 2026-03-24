"""
Background queue for ingestion work.

Provides bounded in-process queueing so ingestion routes can accept work
immediately and execute it on background workers with tracked job state.
"""

import asyncio
import logging
import os
import tempfile
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urlparse

import httpx

from src.api.dependencies import get_convex_client, get_graph_builder, get_orchestrator
from src.config.settings import settings
from src.config.metrics import metrics
from src.services.job_manager import JobStep, job_manager

logger = logging.getLogger(__name__)


def is_allowed_download_url(file_url: str) -> bool:
    """Restrict server-side downloads to trusted hosts."""
    parsed = urlparse(file_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False

    allowed_hosts = {urlparse(settings.convex_url).hostname, "localhost", "127.0.0.1"}
    return parsed.hostname in {host for host in allowed_hosts if host}


@dataclass(slots=True)
class QueuedIngestionJob:
    """Represents one queued ingestion task."""

    job_id: str
    kind: Literal["document", "url"]
    payload: dict[str, Any]


class IngestionQueueService:
    """Runs queued ingestion tasks on background workers."""

    def __init__(self, worker_count: int, max_size: int) -> None:
        self.worker_count = worker_count
        self.max_size = max_size
        self._queue: asyncio.Queue[QueuedIngestionJob | None] = asyncio.Queue(maxsize=max_size)
        self._workers: list[asyncio.Task[None]] = []
        self._started = False

    @property
    def size(self) -> int:
        """Return current queue depth."""
        return self._queue.qsize()

    @property
    def active_worker_count(self) -> int:
        """Return the number of active worker tasks."""
        return len(self._workers)

    def _record_queue_metrics(self) -> None:
        """Update queue depth and worker gauges."""
        metrics.update_ingestion_queue(depth=self.size, workers=len(self._workers))

    async def _notify_convex_job_status(
        self,
        convex_client: Any,
        convex_job_id: str | None,
        *,
        status: str,
        progress: int | None = None,
        error: str | None = None,
        result: dict | None = None,
    ) -> None:
        """Notify Convex when the ingestion job changes state."""
        if not convex_job_id:
            return

        try:
            await convex_client.update_job_status(
                job_id=convex_job_id,
                status=status,
                progress=progress,
                error=error,
                result=result,
            )
        except Exception as exc:
            logger.debug("Convex job status update failed for %s: %s", convex_job_id, exc)

    async def start(self) -> None:
        """Start worker tasks once during app startup."""
        if self._started:
            return

        self._started = True
        self._workers = [
            asyncio.create_task(self._worker_loop(index), name=f"ingestion-worker-{index}")
            for index in range(self.worker_count)
        ]
        logger.info(
            "Started ingestion queue with %s workers and max size %s",
            self.worker_count,
            self.max_size,
        )
        self._record_queue_metrics()

    async def stop(self) -> None:
        """Stop workers and drain shutdown signals."""
        if not self._started:
            return

        for _ in self._workers:
            await self._queue.put(None)

        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()
        self._started = False
        logger.info("Stopped ingestion queue")
        self._record_queue_metrics()

    async def enqueue_document(self, job_id: str, payload: dict[str, Any]) -> None:
        """Queue a document ingestion task."""
        await self._queue.put(QueuedIngestionJob(job_id=job_id, kind="document", payload=payload))
        self._record_queue_metrics()

    async def enqueue_url(self, job_id: str, payload: dict[str, Any]) -> None:
        """Queue a URL ingestion task."""
        await self._queue.put(QueuedIngestionJob(job_id=job_id, kind="url", payload=payload))
        self._record_queue_metrics()

    async def _worker_loop(self, worker_index: int) -> None:
        """Process queued ingestion jobs sequentially per worker."""
        logger.info("Ingestion worker %s started", worker_index)
        while True:
            queued_job = await self._queue.get()
            if queued_job is None:
                self._queue.task_done()
                logger.info("Ingestion worker %s stopped", worker_index)
                return

            try:
                if queued_job.kind == "document":
                    await self._process_document_job(queued_job)
                else:
                    await self._process_url_job(queued_job)
            except Exception:
                logger.exception(
                    "Unexpected failure while processing queued job %s", queued_job.job_id
                )
            finally:
                self._queue.task_done()
                self._record_queue_metrics()

    async def _process_document_job(self, queued_job: QueuedIngestionJob) -> None:
        """Execute a queued document ingestion job."""
        payload = queued_job.payload
        job_id = queued_job.job_id
        convex_client = get_convex_client()
        orchestrator = get_orchestrator()
        graph_builder = get_graph_builder()

        document_id = payload["document_id"]
        filename = payload["filename"]
        file_type = payload["file_type"]
        file_url = payload.get("file_url")
        storage_id = payload["storage_id"]
        user_id = payload.get("user_id")
        workspace_id = payload.get("workspace_id")
        convex_job_id = payload.get("convex_job_id")

        temp_path: str | None = None
        file_size = 0

        try:
            await job_manager.start_job(job_id)
            await self._notify_convex_job_status(
                convex_client,
                convex_job_id,
                status="running",
                progress=5,
            )
            await job_manager.update_progress(
                job_id,
                JobStep.DOWNLOADING,
                5,
                f"Downloading {filename}...",
            )

            if file_url:
                if not is_allowed_download_url(file_url):
                    raise ValueError("Untrusted file URL")

                max_size = settings.max_file_size_mb * 1024 * 1024
                ext = os.path.splitext(filename)[1] or f".{file_type}"

                async with httpx.AsyncClient() as client:
                    async with client.stream("GET", file_url) as response:
                        response.raise_for_status()

                        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as temp_file:
                            async for chunk in response.aiter_bytes():
                                file_size += len(chunk)
                                if file_size > max_size:
                                    raise ValueError(
                                        "File too large. "
                                        f"Maximum size: {settings.max_file_size_mb}MB"
                                    )
                                temp_file.write(chunk)
                            temp_path = temp_file.name

                if workspace_id:
                    storage_quota = await convex_client.check_quota(
                        workspace_id=workspace_id,
                        resource_type="storage",
                        requested_quantity=file_size,
                    )
                    if not storage_quota.get("allowed", True):
                        raise ValueError(
                            f"Storage quota exceeded: {storage_quota.get('reason', 'quota denied')}"
                        )
            else:
                temp_path_result = await convex_client.download_file(storage_id)
                if temp_path_result:
                    temp_path = str(temp_path_result)
                    if os.path.exists(temp_path):
                        file_size = os.path.getsize(temp_path)

            if not temp_path:
                raise ValueError("Failed to download file for processing")

            await job_manager.update_progress(job_id, JobStep.DOWNLOADING, 100, "Download complete")
            await job_manager.update_progress(job_id, JobStep.PARSING, 15, "Parsing document...")

            result = await orchestrator.process(temp_path)
            if not result.success:
                raise ValueError(result.error or "Document parsing failed")

            await job_manager.update_progress(job_id, JobStep.PARSING, 100, "Document parsed")
            await job_manager.update_progress(
                job_id,
                JobStep.GRAPH_BUILDING,
                20,
                "Building knowledge graph...",
            )

            document = await graph_builder.build_from_parser_result(
                result=result,
                document_id=document_id,
                filename=filename,
                file_type=file_type,
                user_id=user_id,
            )

            await job_manager.update_progress(
                job_id,
                JobStep.GRAPH_BUILDING,
                100,
                "Knowledge graph updated",
            )
            await job_manager.update_progress(job_id, JobStep.FINALIZING, 100, "Finalizing...")
            result_payload = {
                "chunk_count": document.chunk_count,
                "entity_count": document.entity_count,
            }
            await job_manager.complete_job(job_id, result_payload)
            await self._notify_convex_job_status(
                convex_client,
                convex_job_id,
                status="completed",
                progress=100,
                result=result_payload,
            )

            if workspace_id and user_id:
                await convex_client.track_usage(
                    user_id=user_id,
                    workspace_id=workspace_id,
                    resource_type="documents",
                    action="process",
                    quantity=1,
                    metadata={"documentId": document_id, "fileSize": file_size},
                )
                if file_size > 0:
                    await convex_client.track_usage(
                        user_id=user_id,
                        workspace_id=workspace_id,
                        resource_type="storage",
                        action="store",
                        quantity=file_size,
                        metadata={"documentId": document_id},
                    )
                await convex_client.track_usage(
                    user_id=user_id,
                    workspace_id=workspace_id,
                    resource_type="api_calls",
                    action="process_document",
                    quantity=1,
                )
        except Exception as exc:
            logger.exception("Queued document processing failed for %s", document_id)
            await job_manager.fail_job(job_id, str(exc), retry=False)
            await self._notify_convex_job_status(
                convex_client,
                convex_job_id,
                status="failed",
                progress=0,
                error=str(exc),
            )
        finally:
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)

    async def _process_url_job(self, queued_job: QueuedIngestionJob) -> None:
        """Execute a queued URL ingestion job."""
        payload = queued_job.payload
        job_id = queued_job.job_id
        orchestrator = get_orchestrator()
        graph_builder = get_graph_builder()

        document_id = payload["document_id"]
        url = payload["url"]
        user_id = payload.get("user_id")

        try:
            await job_manager.start_job(job_id)
            await job_manager.update_progress(job_id, JobStep.PARSING, 10, f"Fetching {url}...")

            result = await orchestrator.process(url)
            if not result.success:
                raise ValueError(result.error or "URL parsing failed")

            file_type = result.contents[0].content_type.value if result.contents else "web"
            document = await graph_builder.build_from_parser_result(
                result=result,
                document_id=document_id,
                filename=url,
                file_type=file_type,
                user_id=user_id,
            )

            await job_manager.update_progress(job_id, JobStep.GRAPH_BUILDING, 100, "URL processed")
            await job_manager.complete_job(
                job_id,
                {
                    "chunk_count": document.chunk_count,
                    "entity_count": document.entity_count,
                    "source": url,
                },
            )
        except Exception as exc:
            logger.exception("Queued URL processing failed for %s", url)
            await job_manager.fail_job(job_id, str(exc), retry=False)


ingestion_queue = IngestionQueueService(
    worker_count=settings.ingestion_queue_workers,
    max_size=settings.ingestion_queue_size,
)
