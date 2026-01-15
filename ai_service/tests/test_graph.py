"""
Unit tests for knowledge graph modules.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.knowledge_graph.graph_builder import GraphBuilder
from src.knowledge_graph.models import Entity, Relationship, ContentChunk


class TestGraphBuilder:
    """Tests for GraphBuilder class."""

    @pytest.fixture
    def mock_neo4j(self):
        """Mock Neo4j client."""
        return AsyncMock()

    @pytest.fixture
    def mock_extractor(self):
        """Mock entity extractor."""
        extractor = AsyncMock()
        extractor.extract_entities.return_value = (
            [Entity(id="e1", name="Entity1", type="TEST", description="Test entity")],
            [Relationship(source="e1", target="e2", type="RELATED_TO")],
        )
        return extractor

    @pytest.fixture
    def builder(self, mock_neo4j, mock_extractor):
        """Create graph builder."""
        return GraphBuilder(neo4j_client=mock_neo4j, entity_extractor=mock_extractor)

    @pytest.mark.asyncio
    async def test_process_document(self, builder, mock_neo4j):
        """Test full document processing flow."""
        chunks = [
            ContentChunk(
                id="c1",
                content="Test content",
                embedding=[0.1] * 384,
                document_id="d1",
                chunk_index=0,
            )
        ]

        # Mock transaction
        mock_neo4j.session.return_value.__aenter__.return_value = AsyncMock()

        await builder.process_document("d1", chunks)

        # Verify calls
        builder.entity_extractor.extract_entities.assert_called()
        # Verify Neo4j writes
        assert mock_neo4j.session.called


class TestEntityExtractor:
    """Tests for EntityExtractor class."""

    @pytest.fixture
    def extractor(self):
        """Create entity extractor."""
        from src.knowledge_graph.entity_extractor import EntityExtractor

        return EntityExtractor()

    @pytest.mark.asyncio
    async def test_extract_entities_mock_llm(self, extractor):
        """Test entity extraction with mocked LLM response."""

        mock_response = """
        <entities>
        [
            {"name": "SAGE", "type": "SYSTEM", "description": "AI System"},
            {"name": "Python", "type": "LANGUAGE", "description": "Programming Language"}
        ]
        </entities>
        <relationships>
        [
            {"source": "SAGE", "target": "Python", "type": "WRITTEN_IN"}
        ]
        </relationships>
        """

        with patch("src.knowledge_graph.entity_extractor.llm_client") as mock_llm:
            mock_llm.generate.return_value = MagicMock(content=mock_response)

            entities, relationships = await extractor.extract_entities("SAGE is written in Python.")

            assert len(entities) == 2
            assert entities[0].name == "SAGE"
            assert entities[1].name == "Python"

            assert len(relationships) == 1
            assert relationships[0].source == "SAGE"
            assert relationships[0].target == "Python"
