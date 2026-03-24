"""
Unit tests for service helpers.
"""

from unittest.mock import AsyncMock, patch

import pytest

from src.services.job_manager import JobManager, JobStatus, JobStep


class TestJobManager:
    """Tests for JobManager."""

    @pytest.fixture
    def manager(self):
        return JobManager(sync_to_convex=False)

    @pytest.mark.asyncio
    async def test_create_job(self, manager):
        """Test job creation."""
        job = await manager.create_job("doc_1")

        assert job.document_id == "doc_1"
        assert job.status == JobStatus.PENDING
        assert job.current_step is None

    @pytest.mark.asyncio
    async def test_enqueue_job(self, manager):
        """Test queued job state."""
        job = await manager.create_job("doc_1")

        queued = await manager.enqueue_job(job.id, "Queued document")

        assert queued is True
        assert job.status == JobStatus.QUEUED
        assert job.message == "Queued document"

    @pytest.mark.asyncio
    async def test_update_progress(self, manager):
        """Test progress updates."""
        job = await manager.create_job("doc_1")
        await manager.start_job(job.id)

        await manager.update_progress(job.id, JobStep.CHUNKING, 50.0, "Halfway done")

        assert job.step_history[-1].progress == 50.0
        assert job.current_step == JobStep.CHUNKING
        assert job.status == JobStatus.RUNNING

    @pytest.mark.asyncio
    async def test_complete_job(self):
        """Test job completion with Convex sync enabled."""
        manager = JobManager(sync_to_convex=True)
        job = await manager.create_job("doc_1")

        with patch("src.services.job_manager.get_convex_client") as get_convex_client:
            convex_client = AsyncMock()
            get_convex_client.return_value = convex_client

            await manager.complete_job(job.id, {"chunk_count": 2})

        assert job.status == JobStatus.COMPLETED
        assert job.completed_at is not None
        convex_client.update_document_status.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_fail_job(self):
        """Test job failure without retry."""
        manager = JobManager(sync_to_convex=True)
        job = await manager.create_job("doc_1")

        with patch("src.services.job_manager.get_convex_client") as get_convex_client:
            convex_client = AsyncMock()
            get_convex_client.return_value = convex_client

            await manager.fail_job(job.id, "Test error", retry=False)

        assert job.status == JobStatus.FAILED
        assert job.error == "Test error"
        convex_client.update_document_status.assert_awaited_once()
