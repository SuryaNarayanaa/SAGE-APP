"""
Tests for Ingestion API endpoints.
"""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from httpx import AsyncClient, ASGITransport
from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import ValidationError
from starlette.requests import Request

# Import the router
from src.api.routes.ingest import (
    ProcessRequest,
    ProcessURLRequest,
    WebhookDeleteRequest,
    delete_document,
    get_document_chunks,
    get_documents,
    get_job_status,
    get_processing_status,
    get_supported_types,
    process_document,
    process_url,
    router,
    webhook_delete_document,
)
from src.auth.models import UserContext
from src.api.dependencies import get_convex_client, get_orchestrator, get_graph_builder
from src.services.ingestion_queue import ingestion_queue
from src.services.job_manager import job_manager

# Create a test app
app = FastAPI()
app.include_router(router)


def make_request(
    query_string: str = "",
    body: bytes = b"",
    headers: dict[str, str] | None = None,
    user_context: UserContext | None = None,
) -> Request:
    """Create a minimal Starlette request object for direct route tests."""

    async def receive() -> dict[str, object]:
        return {"type": "http.request", "body": body, "more_body": False}

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [
            (key.lower().encode("latin-1"), value.encode("latin-1"))
            for key, value in (headers or {}).items()
        ],
        "query_string": query_string.encode(),
    }
    request = Request(scope, receive)
    if user_context is not None:
        request.state.user_context = user_context
    return request


@pytest_asyncio.fixture
async def client():
    """Create test client."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture(autouse=True)
def clear_jobs():
    """Reset in-memory job state between tests."""
    job_manager._jobs.clear()
    job_manager._document_jobs.clear()
    job_manager._listeners.clear()
    yield
    job_manager._jobs.clear()
    job_manager._document_jobs.clear()
    job_manager._listeners.clear()


@pytest.fixture
def mock_convex_client():
    """Mock ConvexClient."""
    mock = MagicMock()
    mock.download_file = AsyncMock(return_value="/tmp/test.pdf")
    mock.update_document_status = AsyncMock()
    mock.update_job_progress = AsyncMock()
    mock.delete_document = AsyncMock(return_value=True)
    return mock


@pytest.fixture
def mock_orchestrator():
    """Mock IngestionOrchestrator."""
    mock = MagicMock()
    mock.process = AsyncMock()
    mock.get_supported_types = MagicMock(
        return_value={
            "pdf": ["pdf"],
            "audio": ["mp3", "wav"],
            "video": ["mp4", "avi"],
            "image": ["png", "jpg"],
        }
    )
    return mock


@pytest.fixture
def mock_graph_builder():
    """Mock GraphBuilder."""
    mock = MagicMock()
    mock.build_from_parser_result = AsyncMock()
    return mock


@pytest.fixture
def mock_neo4j_client():
    """Mock Neo4jClient."""
    mock = MagicMock()
    mock.get_document = AsyncMock()
    mock.get_chunks_by_document = AsyncMock(return_value=[])
    mock.get_all_documents = AsyncMock(return_value=[])
    mock.delete_document = AsyncMock(return_value=True)
    mock.delete_document_by_convex_id = AsyncMock(return_value=True)
    mock.delete_documents_batch = AsyncMock(return_value=1)
    return mock


class TestProcessEndpoint:
    """Tests for POST /api/process endpoint."""

    @pytest.mark.asyncio
    async def test_process_document_missing_fields(self, client):
        """Test that required fields are validated by the request model."""
        with pytest.raises(ValidationError):
            ProcessRequest.model_validate({})

    @pytest.mark.asyncio
    async def test_process_document_success(
        self, client, mock_orchestrator, mock_convex_client, mock_graph_builder
    ):
        """Test successful document queueing."""
        mock_convex_client.check_quota = AsyncMock(return_value={"allowed": True})

        with patch.object(ingestion_queue, "enqueue_document", new=AsyncMock()) as enqueue_document:
            response = await process_document(
                http_request=make_request(),
                request=ProcessRequest(
                    storageId="storage123",
                    documentId="doc123",
                    filename="test.pdf",
                    fileType="pdf",
                    jobId="job-123",
                ),
                background_tasks=BackgroundTasks(),
                convex_client=mock_convex_client,
            )

        assert response.success is True
        assert response.document_id == "doc123"
        assert response.status == "queued"
        assert response.job_id is not None
        enqueue_document.assert_awaited_once()
        assert enqueue_document.await_args.args[1]["convex_job_id"] == "job-123"
        mock_orchestrator.process.assert_not_called()
        mock_graph_builder.build_from_parser_result.assert_not_called()

    @pytest.mark.asyncio
    async def test_process_document_prefers_authenticated_request_context(
        self, mock_orchestrator, mock_convex_client, mock_graph_builder
    ):
        """Test authenticated request context overrides caller-supplied ownership."""
        mock_convex_client.check_quota = AsyncMock(return_value={"allowed": True})
        with patch.object(ingestion_queue, "enqueue_document", new=AsyncMock()) as enqueue_document:
            await process_document(
                http_request=make_request(
                    user_context=UserContext(
                        user_id="auth-user",
                        workspace_id="workspace-1",
                        scopes=["admin:*"],
                        api_key_id="internal-service",
                    )
                ),
                request=ProcessRequest(
                    storageId="storage123",
                    documentId="doc123",
                    filename="test.pdf",
                    fileType="pdf",
                    userId="caller-user",
                    workspaceId="caller-workspace",
                    jobId="job-abc",
                ),
                background_tasks=BackgroundTasks(),
                convex_client=mock_convex_client,
            )

        payload = enqueue_document.await_args.args[1]
        assert payload["user_id"] == "auth-user"
        assert payload["workspace_id"] == "workspace-1"
        assert payload["convex_job_id"] == "job-abc"
        mock_convex_client.check_quota.assert_awaited_once_with(
            workspace_id="workspace-1",
            resource_type="documents",
            requested_quantity=1,
        )


class TestProcessURLEndpoint:
    """Tests for POST /api/process-url endpoint."""

    @pytest.mark.asyncio
    async def test_process_url_missing_url(self, client):
        """Test that URL is required by the request model."""
        with pytest.raises(ValidationError):
            ProcessURLRequest.model_validate({})

    @pytest.mark.asyncio
    async def test_process_url_with_valid_youtube(
        self, client, mock_orchestrator, mock_graph_builder
    ):
        """Test queueing a YouTube URL."""
        with patch.object(ingestion_queue, "enqueue_url", new=AsyncMock()) as enqueue_url:
            response = await process_url(
                http_request=make_request(),
                request=ProcessURLRequest(url="https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
            )

        assert response.success is True
        assert response.status == "queued"
        assert response.job_id is not None
        enqueue_url.assert_awaited_once()
        mock_orchestrator.process.assert_not_called()
        mock_graph_builder.build_from_parser_result.assert_not_called()


class TestJobStatusEndpoint:
    """Tests for GET /api/jobs/{job_id} endpoint."""

    @pytest.mark.asyncio
    async def test_get_job_status_returns_enqueued_job(self):
        """Test queued job status retrieval."""
        job = await job_manager.create_job("doc-123")
        await job_manager.enqueue_job(job.id, "Queued document")

        response = await get_job_status(job.id)

        assert response.id == job.id
        assert response.document_id == "doc-123"
        assert response.status == "queued"


class TestStatusEndpoint:
    """Tests for GET /api/status/{document_id} endpoint."""

    @pytest.mark.asyncio
    async def test_get_status_not_found(self, client, mock_neo4j_client):
        """Test status for non-existent document."""
        mock_neo4j_client.get_document.return_value = None

        with pytest.raises(HTTPException) as exc_info:
            await get_processing_status(
                request=make_request(),
                document_id="nonexistent123",
                neo4j_client=mock_neo4j_client,
            )

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_get_status_success(self, client, mock_neo4j_client):
        """Test successful status retrieval."""
        from datetime import datetime

        mock_doc = MagicMock()
        mock_doc.id = "doc123"
        mock_doc.filename = "test.pdf"
        mock_doc.status = "completed"
        mock_doc.chunk_count = 10
        mock_doc.entity_count = 5
        mock_doc.user_id = "user123"
        mock_doc.created_at = datetime.now()
        mock_doc.processed_at = datetime.now()

        mock_neo4j_client.get_document.return_value = mock_doc

        data = await get_processing_status(
            request=make_request(query_string="user_id=user123"),
            document_id="doc123",
            user_id="user123",
            neo4j_client=mock_neo4j_client,
        )

        assert data["document_id"] == "doc123"
        assert data["status"] == "completed"

    @pytest.mark.asyncio
    async def test_get_status_forbidden_for_other_user(self, client, mock_neo4j_client):
        """Test status is hidden from another user."""
        mock_doc = MagicMock()
        mock_doc.user_id = "owner123"
        mock_neo4j_client.get_document.return_value = mock_doc

        with pytest.raises(HTTPException) as exc_info:
            await get_processing_status(
                request=make_request(query_string="user_id=user123"),
                document_id="doc123",
                user_id="user123",
                neo4j_client=mock_neo4j_client,
            )

        assert exc_info.value.status_code == 404


class TestDocumentsEndpoint:
    """Tests for GET /api/documents endpoint."""

    @pytest.mark.asyncio
    async def test_get_documents_empty(self, client, mock_neo4j_client):
        """Test empty documents list."""
        mock_neo4j_client.get_all_documents.return_value = []

        response = await get_documents(
            request=make_request(),
            neo4j_client=mock_neo4j_client,
        )

        assert response == []

    @pytest.mark.asyncio
    async def test_get_documents_with_user_filter(self, client, mock_neo4j_client):
        """Test documents filtered by user."""
        mock_neo4j_client.get_all_documents.return_value = []

        response = await get_documents(
            request=make_request(query_string="user_id=user123"),
            user_id="user123",
            neo4j_client=mock_neo4j_client,
        )

        assert response == []
        mock_neo4j_client.get_all_documents.assert_called_once_with(user_id="user123", limit=50)


class TestDeleteEndpoint:
    """Tests for DELETE /api/document/{document_id} endpoint."""

    @pytest.mark.asyncio
    async def test_delete_document_not_found(self, client, mock_neo4j_client):
        """Test deleting non-existent document."""
        mock_neo4j_client.get_document.return_value = None
        mock_neo4j_client.delete_document.return_value = False

        with pytest.raises(HTTPException) as exc_info:
            await delete_document(
                request=make_request(),
                document_id="nonexistent123",
                convex_client=MagicMock(),
                neo4j_client=mock_neo4j_client,
            )

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_document_success(self, client, mock_neo4j_client, mock_convex_client):
        """Test successful document deletion."""
        mock_doc = MagicMock()
        mock_doc.convex_document_id = "convex123"
        mock_doc.user_id = "user123"
        mock_neo4j_client.get_document.return_value = mock_doc
        mock_neo4j_client.delete_document.return_value = True

        response = await delete_document(
            request=make_request(query_string="user_id=user123"),
            document_id="doc123",
            user_id="user123",
            convex_client=mock_convex_client,
            neo4j_client=mock_neo4j_client,
        )

        assert response["success"] is True


class TestWebhookDeleteEndpoint:
    """Tests for POST /api/webhook/delete endpoint."""

    @pytest.mark.asyncio
    async def test_webhook_delete_success(self, client, mock_neo4j_client):
        """Test webhook delete for existing document."""
        mock_neo4j_client.delete_document_by_convex_id.return_value = True
        body = b'{"documentId":"convex123"}'

        with patch("src.api.routes.ingest._verify_webhook_signature", return_value=True):
            response = await webhook_delete_document(
                request=WebhookDeleteRequest(documentId="convex123"),
                raw_request=make_request(
                    body=body,
                    headers={"X-Webhook-Signature": "valid"},
                ),
                neo4j_client=mock_neo4j_client,
            )

        assert response["success"] is True

    @pytest.mark.asyncio
    async def test_webhook_delete_not_found(self, client, mock_neo4j_client):
        """Test webhook delete for non-existent document (should still succeed)."""
        mock_neo4j_client.delete_document_by_convex_id.return_value = False
        body = b'{"documentId":"unknown123"}'

        with patch("src.api.routes.ingest._verify_webhook_signature", return_value=True):
            response = await webhook_delete_document(
                request=WebhookDeleteRequest(documentId="unknown123"),
                raw_request=make_request(
                    body=body,
                    headers={"X-Webhook-Signature": "valid"},
                ),
                neo4j_client=mock_neo4j_client,
            )

        assert response["success"] is True


class TestSupportedTypesEndpoint:
    """Tests for GET /api/supported-types endpoint."""

    @pytest.mark.asyncio
    async def test_get_supported_types(self, client, mock_orchestrator):
        """Test getting supported file types."""
        response = await get_supported_types(orchestrator=mock_orchestrator)
        assert "types" in response.model_dump()


class TestChunksEndpoint:
    """Tests for GET /api/document/{document_id}/chunks endpoint."""

    @pytest.mark.asyncio
    async def test_get_chunks_empty(self, client, mock_neo4j_client):
        """Test getting chunks for document with no chunks."""
        mock_doc = MagicMock()
        mock_doc.user_id = "user123"
        mock_neo4j_client.get_document.return_value = mock_doc
        mock_neo4j_client.get_chunks_by_document.return_value = []

        response = await get_document_chunks(
            request=make_request(query_string="user_id=user123"),
            document_id="doc123",
            user_id="user123",
            neo4j_client=mock_neo4j_client,
        )

        assert response == []

    @pytest.mark.asyncio
    async def test_get_chunks_with_limit(self, client, mock_neo4j_client):
        """Test getting chunks with limit parameter."""
        mock_doc = MagicMock()
        mock_doc.user_id = "user123"
        mock_neo4j_client.get_document.return_value = mock_doc
        mock_chunks = [
            MagicMock(
                id=f"chunk{i}",
                content=f"Content {i}",
                page_number=1,
                chunk_index=i,
                char_count=100,
                word_count=20,
            )
            for i in range(5)
        ]
        mock_neo4j_client.get_chunks_by_document.return_value = mock_chunks

        data = await get_document_chunks(
            request=make_request(query_string="limit=3&user_id=user123"),
            document_id="doc123",
            limit=3,
            user_id="user123",
            neo4j_client=mock_neo4j_client,
        )

        assert len(data) <= 3

    @pytest.mark.asyncio
    async def test_get_chunks_hidden_for_other_user(self, client, mock_neo4j_client):
        """Test chunk access is hidden from another user."""
        mock_doc = MagicMock()
        mock_doc.user_id = "owner123"
        mock_neo4j_client.get_document.return_value = mock_doc

        with pytest.raises(HTTPException) as exc_info:
            await get_document_chunks(
                request=make_request(query_string="user_id=user123"),
                document_id="doc123",
                user_id="user123",
                neo4j_client=mock_neo4j_client,
            )

        assert exc_info.value.status_code == 404
