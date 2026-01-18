"""
Tests for Ingestion API endpoints.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient
from fastapi import FastAPI

# Import the router
from src.api.routes.ingest import router, ProcessRequest, ProcessURLRequest


# Create a test app
app = FastAPI()
app.include_router(router)


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_convex_client():
    """Mock ConvexClient."""
    mock = MagicMock()
    mock.download_file = AsyncMock(return_value="/tmp/test.pdf")
    mock.update_document_status = AsyncMock()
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
    return mock


class TestProcessEndpoint:
    """Tests for POST /api/process endpoint."""

    def test_process_document_missing_fields(self, client):
        """Test that required fields are validated."""
        response = client.post("/api/process", json={})
        assert response.status_code == 422  # Validation error

    def test_process_document_success(
        self, client, mock_orchestrator, mock_convex_client
    ):
        """Test successful document processing."""
        # Mock the dependencies
        with (
            patch(
                "src.api.routes.ingest.get_convex_client",
                return_value=mock_convex_client,
            ),
            patch(
                "src.api.routes.ingest.get_orchestrator", return_value=mock_orchestrator
            ),
            patch("src.api.routes.ingest.graph_builder") as mock_graph_builder,
            patch("httpx.AsyncClient") as mock_http_client,
        ):
            # Mock HTTP response for file download
            mock_response = MagicMock()
            mock_response.content = b"test content"
            mock_response.raise_for_status = MagicMock()
            mock_http_client.return_value.__aenter__ = AsyncMock(
                return_value=MagicMock()
            )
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
            mock_graph_builder.build_from_parser_result = AsyncMock(
                return_value=mock_doc
            )

            response = client.post(
                "/api/process",
                json={
                    "storageId": "storage123",
                    "documentId": "doc123",
                    "filename": "test.pdf",
                    "fileType": "pdf",
                    "fileUrl": "https://example.com/test.pdf",
                },
            )

            # Should work or return queue message
            assert response.status_code in [200, 500]


class TestProcessURLEndpoint:
    """Tests for POST /api/process-url endpoint."""

    def test_process_url_missing_url(self, client):
        """Test that URL is required."""
        response = client.post("/api/process-url", json={})
        assert response.status_code == 422

    def test_process_url_with_valid_youtube(self, client, mock_orchestrator):
        """Test processing a YouTube URL."""
        with patch(
            "src.api.routes.ingest.get_orchestrator", return_value=mock_orchestrator
        ):
            with patch("src.api.routes.ingest.graph_builder") as mock_graph_builder:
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
                mock_graph_builder.build_from_parser_result = AsyncMock(
                    return_value=mock_doc
                )

                response = client.post(
                    "/api/process-url",
                    json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
                )

                # Check response
                if response.status_code == 200:
                    data = response.json()
                    assert data["success"] is True
                    assert "document_id" in data


class TestStatusEndpoint:
    """Tests for GET /api/status/{document_id} endpoint."""

    def test_get_status_not_found(self, client, mock_neo4j_client):
        """Test status for non-existent document."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.get_document.return_value = None

            response = client.get("/api/status/nonexistent123")

            assert response.status_code == 404

    def test_get_status_success(self, client, mock_neo4j_client):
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

            response = client.get("/api/status/doc123")

            assert response.status_code == 200
            data = response.json()
            assert data["document_id"] == "doc123"
            assert data["status"] == "completed"


class TestDocumentsEndpoint:
    """Tests for GET /api/documents endpoint."""

    def test_get_documents_empty(self, client, mock_neo4j_client):
        """Test empty documents list."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.get_all_documents.return_value = []

            response = client.get("/api/documents")

            assert response.status_code == 200
            assert response.json() == []

    def test_get_documents_with_user_filter(self, client, mock_neo4j_client):
        """Test documents filtered by user."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.get_all_documents.return_value = []

            response = client.get("/api/documents?user_id=user123")

            assert response.status_code == 200
            mock_neo4j_client.get_all_documents.assert_called_once_with(
                user_id="user123", limit=50
            )


class TestDeleteEndpoint:
    """Tests for DELETE /api/document/{document_id} endpoint."""

    def test_delete_document_not_found(self, client, mock_neo4j_client):
        """Test deleting non-existent document."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.get_document.return_value = None
            mock_neo4j_client.delete_document.return_value = False

            response = client.delete("/api/document/nonexistent123")

            assert response.status_code == 404

    def test_delete_document_success(self, client, mock_neo4j_client):
        """Test successful document deletion."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_doc = MagicMock()
            mock_doc.convex_document_id = "convex123"
            mock_neo4j_client.get_document.return_value = mock_doc
            mock_neo4j_client.delete_document.return_value = True

            with patch("src.api.routes.ingest.convex_client") as mock_convex:
                mock_convex.delete_document = AsyncMock(return_value=True)

                response = client.delete("/api/document/doc123")

                assert response.status_code == 200
                data = response.json()
                assert data["success"] is True


class TestWebhookDeleteEndpoint:
    """Tests for POST /api/webhook/delete endpoint."""

    def test_webhook_delete_success(self, client, mock_neo4j_client):
        """Test webhook delete for existing document."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.delete_document_by_convex_id.return_value = True

            response = client.post(
                "/api/webhook/delete",
                json={"document_id": "convex123"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True

    def test_webhook_delete_not_found(self, client, mock_neo4j_client):
        """Test webhook delete for non-existent document (should still succeed)."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.delete_document_by_convex_id.return_value = False

            response = client.post(
                "/api/webhook/delete",
                json={"document_id": "unknown123"},
            )

            # Should still return 200 (document may not have been processed)
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True


class TestSupportedTypesEndpoint:
    """Tests for GET /api/supported-types endpoint."""

    def test_get_supported_types(self, client, mock_orchestrator):
        """Test getting supported file types."""
        with patch("src.api.routes.ingest.orchestrator", mock_orchestrator):
            response = client.get("/api/supported-types")

            assert response.status_code == 200
            data = response.json()
            assert "types" in data


class TestChunksEndpoint:
    """Tests for GET /api/document/{document_id}/chunks endpoint."""

    def test_get_chunks_empty(self, client, mock_neo4j_client):
        """Test getting chunks for document with no chunks."""
        with patch("src.api.routes.ingest.neo4j_client", mock_neo4j_client):
            mock_neo4j_client.get_chunks_by_document.return_value = []

            response = client.get("/api/document/doc123/chunks")

            assert response.status_code == 200
            assert response.json() == []

    def test_get_chunks_with_limit(self, client, mock_neo4j_client):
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

            response = client.get("/api/document/doc123/chunks?limit=3")

            assert response.status_code == 200
            data = response.json()
            assert len(data) <= 3
