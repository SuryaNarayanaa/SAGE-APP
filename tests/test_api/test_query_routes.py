"""
Tests for Query API endpoints.
"""

import pytest
import pytest_asyncio
from unittest.mock import MagicMock, patch, AsyncMock
from httpx import AsyncClient, ASGITransport
from fastapi import FastAPI

# Import the router
from src.api.routes.query import router
from src.api.dependencies import get_convex_client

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


class TestAskEndpoint:
    """Tests for POST /query/ask endpoint."""

    @pytest.mark.asyncio
    async def test_ask_missing_fields(self, client):
        """Test that required fields are validated."""
        app.dependency_overrides[get_convex_client] = lambda: MagicMock()
        try:
            response = await client.post("/query/ask", json={})
            assert response.status_code == 422  # Validation error
        finally:
            app.dependency_overrides = {}

    @pytest.mark.asyncio
    async def test_ask_success_camel_case(
        self, client, mock_hybrid_retriever, mock_synthesizer, mock_convex_client
    ):
        """Test successful query with camelCase fields (verifying fix)."""
        app.dependency_overrides[get_convex_client] = lambda: mock_convex_client

        try:
            with (
                patch("src.api.routes.query.hybrid_retriever", mock_hybrid_retriever),
                patch("src.api.routes.query.synthesizer", mock_synthesizer),
            ):
                # Mock search result
                mock_context = MagicMock()
                mock_context.content = "Test content"
                mock_context.source.value = "vector"
                mock_context.score = 0.9
                mock_context.document_id = "doc1"
                mock_context.chunk_id = "chunk1"
                mock_context.page_number = 1
                mock_context.url = "http://example.com"
                mock_context.timestamp_start = None
                mock_context.timestamp_end = None

                mock_search_result = MagicMock()
                mock_search_result.contexts = [mock_context]
                mock_hybrid_retriever.search.return_value = mock_search_result

                # Mock synthesis result
                mock_citation = MagicMock()
                mock_citation.index = 1
                mock_citation.source_type = "pdf"
                mock_citation.content_snippet = "snippet"
                mock_citation.document_id = "doc1"
                mock_citation.chunk_id = "chunk1"
                mock_citation.page_number = 1
                mock_citation.url = None
                mock_citation.timestamp_start = None
                mock_citation.timestamp_end = None

                mock_answer = MagicMock()
                mock_answer.question = "Test question"
                mock_answer.answer = "Test answer"
                mock_answer.citations = [mock_citation]
                mock_answer.confidence = 0.95
                mock_answer.web_answer = None
                mock_answer.model = "test-model"

                mock_synthesizer.synthesize.return_value = mock_answer

                # Send request with camelCase fields
                response = await client.post(
                    "/query/ask",
                    json={
                        "question": "Test question",
                        "queryId": "query123",
                        "useWebSearch": True,
                        "maxContexts": 3,
                        "userOpenRouterKey": "sk-test",
                        "userModel": "gpt-4",
                    },
                )

                assert response.status_code == 200
                data = response.json()
                assert data["question"] == "Test question"
                assert data["answer"] == "Test answer"
                assert len(data["citations"]) == 1

                # Verify alias mapping worked
                mock_hybrid_retriever.search.assert_called_once()
                call_kwargs = mock_hybrid_retriever.search.call_args[1]
                assert call_kwargs["query"] == "Test question"
                assert call_kwargs["use_web"] is True
                assert call_kwargs["top_k"] == 3

                # Verify synthesizer called with user prefs
                mock_synthesizer.synthesize.assert_called_once()
                synth_kwargs = mock_synthesizer.synthesize.call_args[1]
                assert synth_kwargs["user_openrouter_key"] == "sk-test"
                assert synth_kwargs["user_model"] == "gpt-4"
        finally:
            app.dependency_overrides = {}

    @pytest.mark.asyncio
    async def test_ask_question_error(
        self, client, mock_convex_client, mock_hybrid_retriever
    ):
        """Test error handling in ask endpoint."""
        app.dependency_overrides[get_convex_client] = lambda: mock_convex_client

        try:
            with patch("src.api.routes.query.hybrid_retriever", mock_hybrid_retriever):
                mock_hybrid_retriever.search.side_effect = Exception("Search failed")

                response = await client.post(
                    "/query/ask",
                    json={"question": "Test question"},
                )

                assert response.status_code == 500
                assert "Search failed" in response.json()["detail"]
        finally:
            app.dependency_overrides = {}


class TestNeuralQueryEndpoint:
    """Tests for POST /query/neural-query endpoint."""

    @pytest.mark.asyncio
    async def test_neural_query_camel_case(
        self, client, mock_hybrid_retriever, mock_synthesizer, mock_convex_client
    ):
        """Test neural query with camelCase fields."""
        app.dependency_overrides[get_convex_client] = lambda: mock_convex_client

        try:
            with (
                patch("src.api.routes.query.hybrid_retriever", mock_hybrid_retriever),
                patch("src.api.routes.query.synthesizer", mock_synthesizer),
            ):
                # Setup mocks (minimal for this test)
                mock_search_result = MagicMock()
                mock_search_result.contexts = []
                mock_hybrid_retriever.search_neural.return_value = mock_search_result

                mock_answer = MagicMock()
                mock_answer.question = "Test"
                mock_answer.answer = "Answer"
                mock_answer.citations = []
                mock_answer.confidence = 1.0
                mock_answer.web_answer = None
                mock_answer.model = "test-model"
                mock_synthesizer.synthesize.return_value = mock_answer

                response = await client.post(
                    "/query/neural-query",
                    json={
                        "question": "Test",
                        "queryId": "q1",
                        "expandQuery": True,
                        "rerank": True,
                        "useWebSearch": False,
                    },
                )

                assert response.status_code == 200

                # Verify alias mapping
                mock_hybrid_retriever.search_neural.assert_called_once()
                call_kwargs = mock_hybrid_retriever.search_neural.call_args[1]
                assert call_kwargs["expand"] is True
                assert call_kwargs["rerank"] is True
        finally:
            app.dependency_overrides = {}


class TestGlobalSearchEndpoint:
    """Tests for POST /query/global-search endpoint."""

    @pytest.mark.asyncio
    async def test_global_search_success(
        self, client, mock_convex_client, mock_hybrid_retriever
    ):
        """Test successful global search."""
        app.dependency_overrides[get_convex_client] = lambda: mock_convex_client

        try:
            with patch("src.api.routes.query.hybrid_retriever", mock_hybrid_retriever):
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

                response = await client.post(
                    "/query/global-search",
                    json={"query": "Global query", "topK": 5},
                )

                assert response.status_code == 200
                data = response.json()
                assert data["query"] == "Global query"
                assert len(data["results"]) == 1
                assert data["results"][0]["content"] == "Test content"
        finally:
            app.dependency_overrides = {}


class TestSearchEndpoint:
    """Tests for POST /query/search endpoint."""

    @pytest.mark.asyncio
    async def test_search_camel_case(self, client, mock_hybrid_retriever):
        """Test search with camelCase fields."""
        with patch("src.api.routes.query.hybrid_retriever", mock_hybrid_retriever):
            mock_search_result = MagicMock()
            mock_search_result.contexts = []
            mock_hybrid_retriever.search.return_value = mock_search_result

            response = await client.post(
                "/query/search",
                json={
                    "query": "test",
                    "queryId": "q1",
                    "topK": 5,
                    "searchType": "hybrid",
                    "documentIds": ["doc1"],
                },
            )

            assert response.status_code == 200

            mock_hybrid_retriever.search.assert_called_once()
            call_kwargs = mock_hybrid_retriever.search.call_args[1]
            assert call_kwargs["top_k"] == 5
            assert call_kwargs["document_ids"] == ["doc1"]

    @pytest.mark.asyncio
    async def test_search_invalid_type(self, client):
        """Test invalid search type."""
        response = await client.post(
            "/query/search",
            json={"query": "test", "searchType": "invalid"},
        )
        assert response.status_code == 400


class TestEntitySearchEndpoint:
    """Tests for POST /query/entity-search endpoint."""

    @pytest.mark.asyncio
    async def test_entity_search_camel_case(self, client):
        """Test entity search with camelCase fields."""
        # Use patch for local import inside function
        with patch("src.retrieval.graph_search.graph_retriever") as mock_retriever:
            mock_result = MagicMock()
            mock_result.chunks = []
            mock_result.entities = []
            mock_result.query_context = "context"
            # Return coroutine for await
            mock_retriever.search_by_entity = AsyncMock(return_value=mock_result)

            response = await client.post(
                "/query/entity-search",
                json={"entityName": "Einstein", "includeRelated": True},
            )

            assert response.status_code == 200

            mock_retriever.search_by_entity.assert_called_once()
            call_kwargs = mock_retriever.search_by_entity.call_args[1]
            assert call_kwargs["entity_name"] == "Einstein"
            assert call_kwargs["include_related"] is True


class TestCitationEndpoint:
    """Tests for GET /query/citation/{chunk_id} endpoint."""

    @pytest.mark.asyncio
    async def test_get_citation_success(self, client, mock_neo4j_client):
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

            response = await client.get("/query/citation/chunk1")

            assert response.status_code == 200
            data = response.json()
            assert data["chunk"]["content"] == "Chunk content"
            assert data["document"]["filename"] == "test.pdf"
            assert len(data["entities"]) == 1

    @pytest.mark.asyncio
    async def test_get_citation_not_found(self, client, mock_neo4j_client):
        """Test citation not found."""
        with patch("src.api.routes.query.neo4j_client", mock_neo4j_client):
            # Return context with None chunk
            mock_neo4j_client.get_chunk_context.return_value = {
                "chunk": None,
                "document": None,
                "adjacent_chunks": [],
                "entities": [],
            }

            response = await client.get("/query/citation/nonexistent")

            assert response.status_code == 404
