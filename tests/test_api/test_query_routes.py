"""
Tests for Query API endpoints.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient
from fastapi import FastAPI
from datetime import datetime

# Import the router
from src.api.routes.query import router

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
    mock.save_query_result = AsyncMock()
    mock.save_citations = AsyncMock()
    return mock


@pytest.fixture
def mock_hybrid_retriever():
    """Mock HybridRetriever."""
    mock = MagicMock()
    mock.search = AsyncMock()
    mock.search_neural = AsyncMock()
    return mock


@pytest.fixture
def mock_synthesizer():
    """Mock Synthesizer."""
    mock = MagicMock()
    mock.synthesize = AsyncMock()
    mock.synthesize_streaming = AsyncMock()
    return mock


@pytest.fixture
def mock_neo4j_client():
    """Mock Neo4jClient."""
    mock = MagicMock()
    mock.get_chunk_context = AsyncMock()
    return mock


@pytest.fixture
def mock_vector_retriever():
    """Mock VectorRetriever."""
    mock = MagicMock()
    mock.search = AsyncMock()
    return mock


@pytest.fixture
def mock_graph_retriever():
    """Mock GraphRetriever."""
    mock = MagicMock()
    mock.search_by_entity = AsyncMock()
    return mock


@pytest.fixture
def mock_web_retriever():
    """Mock WebRetriever."""
    mock = MagicMock()
    mock.search = AsyncMock()
    return mock


class TestAskEndpoint:
    """Tests for POST /query/ask endpoint."""

    def test_ask_question_success(
        self, client, mock_convex_client, mock_hybrid_retriever, mock_synthesizer
    ):
        """Test successful question answering."""
        with (
            patch(
                "src.api.routes.query.get_convex_client",
                return_value=mock_convex_client,
            ),
            patch("src.api.routes.query.hybrid_retriever", mock_hybrid_retriever),
            patch("src.api.routes.query.synthesizer", mock_synthesizer),
        ):
            # Mock search result
            mock_search_result = MagicMock()
            mock_search_result.contexts = []
            mock_hybrid_retriever.search.return_value = mock_search_result

            # Mock synthesis result
            mock_answer = MagicMock()
            mock_answer.question = "Test question"
            mock_answer.answer = "Test answer"
            mock_answer.citations = []
            mock_answer.confidence = 0.95
            mock_answer.web_answer = None
            mock_synthesizer.synthesize.return_value = mock_answer

            response = client.post(
                "/query/ask",
                json={
                    "question": "Test question",
                    "queryId": "q123",
                    "useWebSearch": True,
                },
            )

            assert response.status_code == 200
            data = response.json()
            assert data["question"] == "Test question"
            assert data["answer"] == "Test answer"
            assert data["confidence"] == 0.95

            # Verify calls
            mock_hybrid_retriever.search.assert_called_once()
            mock_synthesizer.synthesize.assert_called_once()
            # Since create_task is used, we can't easily await it in sync test,
            # but we verify the response is correct.

    def test_ask_question_error(
        self, client, mock_convex_client, mock_hybrid_retriever
    ):
        """Test error handling in ask endpoint."""
        with (
            patch(
                "src.api.routes.query.get_convex_client",
                return_value=mock_convex_client,
            ),
            patch("src.api.routes.query.hybrid_retriever", mock_hybrid_retriever),
        ):
            mock_hybrid_retriever.search.side_effect = Exception("Search failed")

            response = client.post(
                "/query/ask",
                json={"question": "Test question"},
            )

            assert response.status_code == 500
            assert "Search failed" in response.json()["detail"]


class TestNeuralQueryEndpoint:
    """Tests for POST /query/neural-query endpoint."""

    def test_neural_query_success(
        self, client, mock_convex_client, mock_hybrid_retriever, mock_synthesizer
    ):
        """Test successful neural query."""
        with (
            patch(
                "src.api.routes.query.get_convex_client",
                return_value=mock_convex_client,
            ),
            patch("src.api.routes.query.hybrid_retriever", mock_hybrid_retriever),
            patch("src.api.routes.query.synthesizer", mock_synthesizer),
        ):
            # Mock search result
            mock_search_result = MagicMock()
            mock_hybrid_retriever.search_neural.return_value = mock_search_result

            # Mock synthesis result
            mock_answer = MagicMock()
            mock_answer.question = "Test question"
            mock_answer.answer = "Neural answer"
            mock_answer.citations = []
            mock_answer.confidence = 0.98
            mock_answer.web_answer = None
            mock_synthesizer.synthesize.return_value = mock_answer

            response = client.post(
                "/query/neural-query",
                json={"question": "Test question", "expandQuery": True, "rerank": True},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["answer"] == "Neural answer"

            mock_hybrid_retriever.search_neural.assert_called_once()


class TestGlobalSearchEndpoint:
    """Tests for POST /query/global-search endpoint."""

    def test_global_search_success(
        self, client, mock_convex_client, mock_hybrid_retriever
    ):
        """Test successful global search."""
        with (
            patch(
                "src.api.routes.query.get_convex_client",
                return_value=mock_convex_client,
            ),
            patch("src.api.routes.query.hybrid_retriever", mock_hybrid_retriever),
        ):
            # Mock contexts
            mock_ctx = MagicMock()
            mock_ctx.content = "Test content"
            mock_ctx.source.value = "vector"
            mock_ctx.score = 0.9
            mock_ctx.document_id = "doc1"
            mock_ctx.chunk_id = "chunk1"
            mock_ctx.page_number = 1
            mock_ctx.url = None
            mock_ctx.metadata = {}

            mock_result = MagicMock()
            mock_result.contexts = [mock_ctx]
            mock_hybrid_retriever.search_neural.return_value = mock_result

            response = client.post(
                "/query/global-search",
                json={"query": "Global query", "topK": 5},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["query"] == "Global query"
            assert len(data["results"]) == 1
            assert data["results"][0]["content"] == "Test content"


class TestSearchEndpoint:
    """Tests for POST /query/search endpoint."""

    def test_search_hybrid(self, client, mock_hybrid_retriever):
        """Test hybrid search type."""
        with patch("src.api.routes.query.hybrid_retriever", mock_hybrid_retriever):
            mock_ctx = MagicMock()
            mock_ctx.content = "Hybrid content"
            mock_ctx.source.value = "vector"
            mock_ctx.score = 0.8
            mock_ctx.document_id = "doc1"
            mock_ctx.chunk_id = "chunk1"
            mock_ctx.page_number = 1
            mock_ctx.url = None

            mock_result = MagicMock()
            mock_result.contexts = [mock_ctx]
            mock_hybrid_retriever.search.return_value = mock_result

            response = client.post(
                "/query/search",
                json={"query": "test", "searchType": "hybrid"},
            )

            assert response.status_code == 200
            assert response.json()["results"][0]["content"] == "Hybrid content"

    def test_search_invalid_type(self, client):
        """Test invalid search type."""
        response = client.post(
            "/query/search",
            json={"query": "test", "searchType": "invalid"},
        )
        assert response.status_code == 400


class TestCitationEndpoint:
    """Tests for GET /query/citation/{chunk_id} endpoint."""

    def test_get_citation_success(self, client, mock_neo4j_client):
        """Test getting citation context."""
        with patch("src.api.routes.query.neo4j_client", mock_neo4j_client):
            # Mock chunk context
            mock_chunk = MagicMock()
            mock_chunk.id = "chunk1"
            mock_chunk.content = "Chunk content"
            mock_chunk.page_number = 1
            mock_chunk.chunk_index = 0
            mock_chunk.timestamp_start = 0.0
            mock_chunk.timestamp_end = 10.0

            mock_doc = MagicMock()
            mock_doc.id = "doc1"
            mock_doc.filename = "test.pdf"
            mock_doc.file_type = "pdf"

            mock_entity = MagicMock()
            mock_entity.id = "e1"
            mock_entity.name = "Entity1"
            mock_entity.entity_type.value = "PERSON"

            mock_context = {
                "chunk": mock_chunk,
                "document": mock_doc,
                "adjacent_chunks": [mock_chunk],
                "entities": [mock_entity],
            }
            mock_neo4j_client.get_chunk_context.return_value = mock_context

            response = client.get("/query/citation/chunk1")

            assert response.status_code == 200
            data = response.json()
            assert data["chunk"]["content"] == "Chunk content"
            assert data["document"]["filename"] == "test.pdf"
            assert len(data["entities"]) == 1

    def test_get_citation_not_found(self, client, mock_neo4j_client):
        """Test citation not found."""
        with patch("src.api.routes.query.neo4j_client", mock_neo4j_client):
            # Return context with None chunk
            mock_neo4j_client.get_chunk_context.return_value = {
                "chunk": None,
                "document": None,
                "adjacent_chunks": [],
                "entities": [],
            }

            response = client.get("/query/citation/nonexistent")

            assert response.status_code == 404
