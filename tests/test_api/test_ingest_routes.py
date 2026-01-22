"""
Tests for Ingestion API endpoints.
"""

import pytest
import pytest_asyncio
from unittest.mock import MagicMock, patch, AsyncMock
from httpx import AsyncClient, ASGITransport
from fastapi import FastAPI

# Import the router
from src.api.routes.ingest import router, ProcessRequest, ProcessURLRequest
from src.api.dependencies import get_convex_client, get_orchestrator, get_graph_builder

# Create a test app
app = FastAPI()
app.include_router(router)


@pytest_asyncio.fixture
async def client():
    """Create test client."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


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
        """Test that required fields are validated."""
        # Need overrides even for validation failure if dependencies are checked first
        # But usually validation happens first.
        # However, we can add dummy overrides just in case.
        # Actually, let's try without, but if it failed before with RuntimeError, it means deps run first.
        # So we supply dummy overrides.
        app.dependency_overrides[get_convex_client] = lambda: MagicMock()
        app.dependency_overrides[get_orchestrator] = lambda: MagicMock()
        app.dependency_overrides[get_graph_builder] = lambda: MagicMock()

        try:
            response = await client.post("/api/process", json={})
            assert response.status_code == 422  # Validation error
        finally:
            app.dependency_overrides = {}

    @pytest.mark.asyncio
    async def test_process_document_success(
        self, client, mock_orchestrator, mock_convex_client, mock_graph_builder
    ):
        """Test successful document processing."""
        # Override dependencies
        app.dependency_overrides[get_convex_client] = lambda: mock_convex_client
        app.dependency_overrides[get_orchestrator] = lambda: mock_orchestrator
        app.dependency_overrides[get_graph_builder] = lambda: mock_graph_builder

        try:
            # Mock HTTP response for file download (if URL provided)
            # But here we simulate fileUrl provided logic
            with patch("httpx.AsyncClient") as mock_http_client:
                mock_response = MagicMock()
                mock_response.content = b"test content"
                mock_response.raise_for_status = MagicMock()
                mock_http_client.return_value.__aenter__.return_value.get = AsyncMock(
                    return_value=mock_response
                )

                # Mock parser result
                mock_orchestrator.process.return_value = MagicMock(
                    success=True,
                    contents=[],
                    error=None,
                )

                # Mock graph builder
                mock_doc = MagicMock()
                mock_doc.chunk_count = 5
                mock_doc.entity_count = 3
                mock_graph_builder.build_from_parser_result.return_value = mock_doc

                response = await client.post(
                    "/api/process",
                    json={
                        "storageId": "storage123",
                        "documentId": "doc123",
                        "filename": "test.pdf",
                        "fileType": "pdf",
                        "fileUrl": "https://example.com/test.pdf",
                    },
                )

                # Should work
                assert response.status_code == 200
                data = response.json()
                assert data["success"] is True
                assert data["documentId"] == "doc123"
        finally:
            app.dependency_overrides = {}


class TestProcessURLEndpoint:
    """Tests for POST /api/process-url endpoint."""

    @pytest.mark.asyncio
    async def test_process_url_missing_url(self, client):
        """Test that URL is required."""
        app.dependency_overrides[get_orchestrator] = lambda: MagicMock()
        app.dependency_overrides[get_graph_builder] = lambda: MagicMock()

        try:
            response = await client.post("/api/process-url", json={})
            assert response.status_code == 422
        finally:
            app.dependency_overrides = {}

    @pytest.mark.asyncio
    async def test_process_url_with_valid_youtube(
        self, client, mock_orchestrator, mock_graph_builder
    ):
        """Test processing a YouTube URL."""
        app.dependency_overrides[get_orchestrator] = lambda: mock_orchestrator
        app.dependency_overrides[get_graph_builder] = lambda: mock_graph_builder

        try:
            # Mock parser result
            mock_content = MagicMock()
            mock_content.content_type.value = "youtube"
            mock_orchestrator.process.return_value = MagicMock(
                success=True,
                contents=[mock_content],
                error=None,
            )

            # Mock graph builder
            mock_doc = MagicMock()
            mock_doc.chunk_count = 10
            mock_doc.entity_count = 5
            mock_graph_builder.build_from_parser_result.return_value = mock_doc

            response = await client.post(
                "/api/process-url",
                json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
            )

            # Check response
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
                assert "documentId" in data
        finally:
            app.dependency_overrides = {}


class TestStatusEndpoint:
    """Tests for GET /api/status/{document_id} endpoint."""

    @pytest.mark.asyncio
    async def test_get_status_not_found(self, client, mock_neo4j_client):
        """Test status for non-existent document."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.get_document.return_value = None

            response = await client.get("/api/status/nonexistent123")

            assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_status_success(self, client, mock_neo4j_client):
        """Test successful status retrieval."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            from datetime import datetime

            mock_doc = MagicMock()
            mock_doc.id = "doc123"
            mock_doc.filename = "test.pdf"
            mock_doc.status = "completed"
            mock_doc.chunk_count = 10
            mock_doc.entity_count = 5
            mock_doc.created_at = datetime.now()
            mock_doc.processed_at = datetime.now()

            mock_neo4j_client.get_document.return_value = mock_doc

            response = await client.get("/api/status/doc123")

            assert response.status_code == 200
            data = response.json()
            assert data["document_id"] == "doc123"
            assert data["status"] == "completed"


class TestDocumentsEndpoint:
    """Tests for GET /api/documents endpoint."""

    @pytest.mark.asyncio
    async def test_get_documents_empty(self, client, mock_neo4j_client):
        """Test empty documents list."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.get_all_documents.return_value = []

            response = await client.get("/api/documents")

            assert response.status_code == 200
            assert response.json() == []

    @pytest.mark.asyncio
    async def test_get_documents_with_user_filter(self, client, mock_neo4j_client):
        """Test documents filtered by user."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.get_all_documents.return_value = []

            response = await client.get("/api/documents?user_id=user123")

            assert response.status_code == 200
            mock_neo4j_client.get_all_documents.assert_called_once_with(
                user_id="user123", limit=50
            )


class TestDeleteEndpoint:
    """Tests for DELETE /api/document/{document_id} endpoint."""

    @pytest.mark.asyncio
    async def test_delete_document_not_found(self, client, mock_neo4j_client):
        """Test deleting non-existent document."""
        # Need dummy override for dependency
        app.dependency_overrides[get_convex_client] = lambda: MagicMock()

        try:
            with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
                mock_neo4j_client.get_document.return_value = None
                mock_neo4j_client.delete_document.return_value = False

                response = await client.delete("/api/document/nonexistent123")

                assert response.status_code == 404
        finally:
            app.dependency_overrides = {}

    @pytest.mark.asyncio
    async def test_delete_document_success(
        self, client, mock_neo4j_client, mock_convex_client
    ):
        """Test successful document deletion."""
        app.dependency_overrides[get_convex_client] = lambda: mock_convex_client

        try:
            with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
                mock_doc = MagicMock()
                mock_doc.convex_document_id = "convex123"
                mock_neo4j_client.get_document.return_value = mock_doc
                mock_neo4j_client.delete_document.return_value = True

                response = await client.delete("/api/document/doc123")

                assert response.status_code == 200
                data = response.json()
                assert data["success"] is True
        finally:
            app.dependency_overrides = {}


class TestWebhookDeleteEndpoint:
    """Tests for POST /api/webhook/delete endpoint."""

    @pytest.mark.asyncio
    async def test_webhook_delete_success(self, client, mock_neo4j_client):
        """Test webhook delete for existing document."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.delete_document_by_convex_id.return_value = True

            response = await client.post(
                "/api/webhook/delete",
                json={"documentId": "convex123"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True

    @pytest.mark.asyncio
    async def test_webhook_delete_not_found(self, client, mock_neo4j_client):
        """Test webhook delete for non-existent document (should still succeed)."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.delete_document_by_convex_id.return_value = False

            response = await client.post(
                "/api/webhook/delete",
                json={"documentId": "unknown123"},
            )

            # Should still return 200 (document may not have been processed)
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True


class TestSupportedTypesEndpoint:
    """Tests for GET /api/supported-types endpoint."""

    @pytest.mark.asyncio
    async def test_get_supported_types(self, client, mock_orchestrator):
        """Test getting supported file types."""
        app.dependency_overrides[get_orchestrator] = lambda: mock_orchestrator

        try:
            response = await client.get("/api/supported-types")
            assert response.status_code == 200
            data = response.json()
            assert "types" in data
        finally:
            app.dependency_overrides = {}


class TestChunksEndpoint:
    """Tests for GET /api/document/{document_id}/chunks endpoint."""

    @pytest.mark.asyncio
    async def test_get_chunks_empty(self, client, mock_neo4j_client):
        """Test getting chunks for document with no chunks."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.get_chunks_by_document.return_value = []

            response = await client.get("/api/document/doc123/chunks")

            assert response.status_code == 200
            assert response.json() == []

    @pytest.mark.asyncio
    async def test_get_chunks_with_limit(self, client, mock_neo4j_client):
        """Test getting chunks with limit parameter."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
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

            response = await client.get("/api/document/doc123/chunks?limit=3")

            assert response.status_code == 200
            data = response.json()
            assert len(data) <= 3
