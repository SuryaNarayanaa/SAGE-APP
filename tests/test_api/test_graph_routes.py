"""
Tests for Graph API endpoints.
"""

import pytest
import pytest_asyncio
from unittest.mock import MagicMock, patch, AsyncMock
from httpx import AsyncClient, ASGITransport
from fastapi import FastAPI

# Import the router
from src.api.routes.graph import router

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
def mock_neo4j_client():
    """Mock Neo4jClient."""
    mock = MagicMock()
    mock.get_document = AsyncMock()
    mock.session = MagicMock()
    return mock


@pytest.fixture
def mock_entity_extractor():
    """Mock EntityExtractor."""
    mock = MagicMock()
    mock.extract_entities_batch = AsyncMock()
    return mock


@pytest.fixture
def mock_graph_builder():
    """Mock GraphBuilder."""
    mock = MagicMock()
    mock.build_from_existing_document = AsyncMock()
    return mock


class TestExtractEntitiesEndpoint:
    """Tests for POST /graph/extract-entities endpoint."""

    @pytest.mark.asyncio
    async def test_extract_entities_success(self, client, mock_entity_extractor):
        """Test successful entity extraction."""
        with patch("src.api.routes.graph.entity_extractor", mock_entity_extractor):
            # Mock extraction result
            mock_entity = MagicMock()
            mock_entity.model_dump.return_value = {
                "id": "e1",
                "name": "Entity1",
                "entity_type": "PERSON",
                "source_chunk_id": "doc1_chunk_0",
            }

            mock_triple = MagicMock()
            mock_triple.model_dump.return_value = {
                "head": "Entity1",
                "tail": "Entity2",
                "relation": "KNOWS",
            }

            mock_entity_extractor.extract_entities_batch.return_value = (
                [mock_entity],
                [mock_triple],
            )

            response = await client.post(
                "/graph/extract-entities",
                json={
                    "documentId": "doc1",
                    "chunks": [{"id": "chunk1", "content": "Test content"}],
                },
            )

            assert response.status_code == 200
            data = response.json()
            assert data["entityCount"] == 1
            assert len(data["entities"]) == 1
            assert len(data["triples"]) == 1


class TestBuildGraphEndpoint:
    """Tests for POST /graph/build endpoint."""

    @pytest.mark.asyncio
    async def test_build_graph_success(self, client, mock_graph_builder):
        """Test successful graph building."""
        with patch("src.api.routes.graph.graph_builder", mock_graph_builder):
            mock_graph_builder.build_from_existing_document.return_value = {
                "node_count": 10,
                "relationship_count": 5,
                "entity_count": 3,
            }

            response = await client.post(
                "/graph/build",
                json={"documentId": "doc1"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["nodeCount"] == 10

    @pytest.mark.asyncio
    async def test_build_graph_not_found(self, client, mock_graph_builder):
        """Test document not found."""
        with patch("src.api.routes.graph.graph_builder", mock_graph_builder):
            mock_graph_builder.build_from_existing_document.side_effect = ValueError(
                "Doc not found"
            )

            response = await client.post(
                "/graph/build",
                json={"documentId": "doc1"},
            )

            assert response.status_code == 404


class TestDocumentGraphEndpoint:
    """Tests for GET /graph/document/{document_id} endpoint."""

    @pytest.mark.asyncio
    async def test_get_document_graph_success(self, client, mock_neo4j_client):
        """Test successful document graph retrieval."""
        with patch("src.api.routes.graph.neo4j_client", mock_neo4j_client):
            # Mock document
            mock_doc = MagicMock()
            mock_doc.id = "doc1"
            mock_doc.filename = "test.pdf"
            mock_doc.file_type = "pdf"
            mock_doc.chunk_count = 1
            mock_doc.entity_count = 1
            mock_doc.user_id = "user123"
            mock_neo4j_client.get_document.return_value = mock_doc

            # Mock session run results
            # First query: nodes (chunks + entities)
            mock_result_nodes = AsyncMock()
            mock_result_nodes.__aiter__.return_value = [
                {
                    "c": {
                        "id": "chunk1",
                        "chunk_index": 0,
                        "page_number": 1,
                        "content": "text",
                    },
                    "entities": [
                        {"id": "e1", "name": "Entity1", "entity_type": "PERSON"}
                    ],
                }
            ]

            # Second query: relationships
            mock_result_rels = AsyncMock()
            mock_result_rels.__aiter__.return_value = [
                {"source": "e1", "target": "e2", "rel_type": "KNOWS"}
            ]

            mock_session = AsyncMock()
            # Use side_effect to return different results for consecutive calls
            mock_session.__aenter__.return_value.run.side_effect = [
                mock_result_nodes,
                mock_result_rels,
            ]
            mock_neo4j_client.session.return_value = mock_session

            response = await client.get("/graph/document/doc1?user_id=user123")

            assert response.status_code == 200
            data = response.json()
            assert len(data["nodes"]) > 0
            assert "links" in data

    @pytest.mark.asyncio
    async def test_get_document_graph_hidden_for_other_user(self, client, mock_neo4j_client):
        """Test document graph is hidden from another user."""
        with patch("src.api.routes.graph.neo4j_client", mock_neo4j_client):
            mock_doc = MagicMock()
            mock_doc.user_id = "owner123"
            mock_neo4j_client.get_document.return_value = mock_doc

            response = await client.get("/graph/document/doc1?user_id=user123")

            assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_entity_graph_success(self, client, mock_neo4j_client):
        """Test successful entity graph retrieval."""
        with patch("src.api.routes.graph.neo4j_client", mock_neo4j_client):
            # Mock result for first query (nodes)
            mock_result_nodes = AsyncMock()
            mock_result_nodes.__aiter__.return_value = [
                {
                    "start": {"id": "e1", "name": "Entity1", "entity_type": "PERSON"},
                    "related": {
                        "id": "e2",
                        "name": "Entity2",
                        "entity_type": "ORGANIZATION",
                    },
                }
            ]

            # Mock result for second query (relationships)
            mock_result_rels = AsyncMock()
            mock_result_rels.__aiter__.return_value = [
                {"source": "e1", "target": "e2", "rel_type": "KNOWS"}
            ]

            mock_session = AsyncMock()
            mock_session.__aenter__.return_value.run.side_effect = [
                mock_result_nodes,
                mock_result_rels,
            ]
            mock_neo4j_client.session.return_value = mock_session

            response = await client.get("/graph/entity/e1")

            assert response.status_code == 200
            data = response.json()
            assert len(data["nodes"]) >= 2


class TestStatsEndpoint:
    """Tests for GET /graph/stats endpoint."""

    @pytest.mark.asyncio
    async def test_get_stats(self, client, mock_neo4j_client):
        """Test getting graph stats."""
        with patch("src.api.routes.graph.neo4j_client", mock_neo4j_client):
            mock_session = AsyncMock()

            # Mock two consecutive runs (nodes, then rels)
            mock_result_nodes = AsyncMock()
            mock_result_nodes.__aiter__.return_value = [
                {"label": "Entity", "count": 10}
            ]

            mock_result_rels = AsyncMock()
            mock_result_rels.__aiter__.return_value = [{"type": "RELATED", "count": 5}]

            mock_session.__aenter__.return_value.run.side_effect = [
                mock_result_nodes,
                mock_result_rels,
            ]
            mock_neo4j_client.session.return_value = mock_session

            response = await client.get("/graph/stats")

            assert response.status_code == 200
            data = response.json()
            assert data["total_nodes"] == 10
            assert data["total_relationships"] == 5
