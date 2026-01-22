"""
Unit tests for services modules.
"""

from unittest.mock import AsyncMock, patch

import pytest

from src.services.job_manager import JobManager, JobStatus, JobStep


class TestJobManager:
    """Tests for JobManager."""

    @pytest.fixture
    def manager(self):
        return JobManager()

    @pytest.mark.asyncio
    async def test_create_job(self, manager):
        """Test job creation."""
        job_id = await manager.create_job("doc_1", "file.pdf")
        job = manager.get_job(job_id)

        assert job.document_id == "doc_1"
        assert job.status == JobStatus.PENDING
        assert job.current_step is None

    @pytest.mark.asyncio
    async def test_update_progress(self, manager):
        """Test progress updates."""
        # Mock convex update
        with patch("src.services.job_manager.convex_client") as mock_convex:
            mock_convex.update_job_progress = AsyncMock()

            job_id = await manager.create_job("doc_1", "file.pdf")

            await manager.update_progress(job_id, JobStep.CHUNKING, 50.0, "Halfway done")

            job = manager.get_job(job_id)
            assert job.step_history[-1].progress == 50.0
            assert job.current_step == JobStep.CHUNKING
            assert job.status == JobStatus.RUNNING

    @pytest.mark.asyncio
    async def test_complete_job(self, manager):
        """Test job completion."""
        job_id = await manager.create_job("doc_1", "file.pdf")

        with patch("src.services.job_manager.convex_client") as mock_convex:
            await manager.complete_job(job_id)

            job = manager.get_job(job_id)
            assert job.status == JobStatus.COMPLETED
            assert job.end_time is not None

    @pytest.mark.asyncio
    async def test_fail_job(self, manager):
        """Test job failure."""
        job_id = await manager.create_job("doc_1", "file.pdf")

        with patch("src.services.job_manager.convex_client") as mock_convex:
            await manager.fail_job(job_id, "Test error")

            job = manager.get_job(job_id)
            assert job.status == JobStatus.FAILED
            assert job.error == "Test error"
