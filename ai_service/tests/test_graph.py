"""
Unit tests for knowledge graph modules.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.knowledge_graph.graph_builder import GraphBuilder
from src.knowledge_graph.models import ContentChunk, Entity, EntityType, Relationship, RelationType
from src.knowledge_graph.relationship_extractor import RelationshipExtractor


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


class TestRelationshipExtractor:
    """Tests for RelationshipExtractor class."""

    @pytest.fixture
    def extractor(self):
        """Create relationship extractor."""
        return RelationshipExtractor()

    @pytest.fixture
    def sample_entities(self):
        """Sample entities for testing."""
        return [
            Entity(
                id="e1",
                name="Tim Cook",
                entity_type=EntityType.PERSON,
                description="CEO of Apple",
            ),
            Entity(
                id="e2",
                name="Apple Inc",
                entity_type=EntityType.ORGANIZATION,
                description="Technology company",
            ),
            Entity(
                id="e3",
                name="Cupertino",
                entity_type=EntityType.LOCATION,
                description="City in California",
            ),
        ]

    def test_map_relation_to_type(self, extractor):
        """Test relation string to RelationType mapping."""
        assert extractor._map_relation_to_type("works for") == RelationType.WORKS_FOR
        assert extractor._map_relation_to_type("WORKS_FOR") == RelationType.WORKS_FOR
        assert extractor._map_relation_to_type("located in") == RelationType.LOCATED_IN
        assert extractor._map_relation_to_type("based in") == RelationType.LOCATED_IN
        assert extractor._map_relation_to_type("part of") == RelationType.PART_OF
        assert extractor._map_relation_to_type("created by") == RelationType.CREATED_BY
        assert extractor._map_relation_to_type("founded") == RelationType.CREATED_BY
        assert extractor._map_relation_to_type("random relation") == RelationType.RELATED_TO

    def test_generate_relationship_id(self, extractor):
        """Test relationship ID generation."""
        id1 = extractor._generate_relationship_id("e1", "e2", "WORKS_FOR")
        id2 = extractor._generate_relationship_id("e1", "e2", "WORKS_FOR")
        id3 = extractor._generate_relationship_id("e2", "e1", "WORKS_FOR")

        # Same inputs should produce same ID
        assert id1 == id2
        # Different inputs should produce different ID
        assert id1 != id3

    @pytest.mark.asyncio
    async def test_extract_relationships_empty_entities(self, extractor):
        """Test that extraction returns empty list with insufficient entities."""
        # Less than 2 entities
        entities = [Entity(id="e1", name="Test", entity_type=EntityType.OTHER)]
        relationships = await extractor.extract_relationships(
            text="Some text",
            entities=entities,
        )
        assert relationships == []

    @pytest.mark.asyncio
    async def test_extract_relationships_short_text(self, extractor, sample_entities):
        """Test that extraction returns empty list for short text."""
        relationships = await extractor.extract_relationships(
            text="Short",
            entities=sample_entities,
        )
        assert relationships == []

    @pytest.mark.asyncio
    async def test_extract_relationships_mock_llm(self, extractor, sample_entities):
        """Test relationship extraction with mocked LLM response."""
        mock_response = """
        [
            {"subject": "Tim Cook", "relation": "WORKS_FOR", "object": "Apple Inc", "confidence": 0.95, "evidence": "Tim Cook is CEO of Apple"},
            {"subject": "Apple Inc", "relation": "LOCATED_IN", "object": "Cupertino", "confidence": 0.9, "evidence": "Apple is headquartered in Cupertino"}
        ]
        """

        with patch.object(extractor, "llm") as mock_llm:
            mock_llm.generate = AsyncMock(
                return_value=MagicMock(content=mock_response, provider="test", model="test")
            )

            relationships = await extractor.extract_relationships(
                text="Tim Cook is the CEO of Apple Inc, which is headquartered in Cupertino.",
                entities=sample_entities,
                source_chunk_id="chunk_1",
            )

            assert len(relationships) == 2

            # Check first relationship
            rel1 = relationships[0]
            assert rel1.source_id == "e1"  # Tim Cook
            assert rel1.target_id == "e2"  # Apple Inc
            assert rel1.relation_type == RelationType.WORKS_FOR
            assert rel1.confidence >= 0.9
            assert rel1.source_chunk_id == "chunk_1"

            # Check second relationship
            rel2 = relationships[1]
            assert rel2.source_id == "e2"  # Apple Inc
            assert rel2.target_id == "e3"  # Cupertino
            assert rel2.relation_type == RelationType.LOCATED_IN

    @pytest.mark.asyncio
    async def test_extract_relationships_batch(self, extractor, sample_entities):
        """Test batch relationship extraction."""
        mock_response = """
        [
            {"subject": "Tim Cook", "relation": "CEO_OF", "object": "Apple Inc", "confidence": 0.95}
        ]
        """

        with patch.object(extractor, "llm") as mock_llm:
            mock_llm.generate = AsyncMock(
                return_value=MagicMock(content=mock_response, provider="test", model="test")
            )

            texts = [
                "Tim Cook leads Apple Inc as CEO.",
                "Apple Inc is based in Cupertino, California.",
            ]

            relationships = await extractor.extract_relationships_batch(
                texts=texts,
                entities=sample_entities,
                source_document_id="doc_123",
            )

            # Should have called LLM for each text chunk
            assert mock_llm.generate.call_count == 2

    @pytest.mark.asyncio
    async def test_extract_relationships_deduplication(self, extractor, sample_entities):
        """Test that duplicate relationships are deduplicated."""
        # Same relationship in both responses
        mock_response = """
        [
            {"subject": "Tim Cook", "relation": "WORKS_FOR", "object": "Apple Inc", "confidence": 0.9}
        ]
        """

        with patch.object(extractor, "llm") as mock_llm:
            mock_llm.generate = AsyncMock(
                return_value=MagicMock(content=mock_response, provider="test", model="test")
            )

            texts = ["Tim Cook works for Apple.", "As CEO, Tim Cook leads Apple."]

            relationships = await extractor.extract_relationships_batch(
                texts=texts,
                entities=sample_entities,
                source_document_id="doc_123",
            )

            # Should have only one unique relationship, but with boosted confidence
            unique_rels = [r for r in relationships if r.source_id == "e1" and r.target_id == "e2"]
            assert len(unique_rels) == 1
            # Confidence should be boosted from seeing it twice
            assert unique_rels[0].confidence >= 0.9

    @pytest.mark.asyncio
    async def test_extract_relationships_filters_low_confidence(self, extractor, sample_entities):
        """Test that low confidence relationships are filtered out."""
        mock_response = """
        [
            {"subject": "Tim Cook", "relation": "WORKS_FOR", "object": "Apple Inc", "confidence": 0.1}
        ]
        """

        with patch.object(extractor, "llm") as mock_llm:
            mock_llm.generate = AsyncMock(
                return_value=MagicMock(content=mock_response, provider="test", model="test")
            )

            relationships = await extractor.extract_relationships(
                text="Tim Cook might be related to Apple Inc in some way.",
                entities=sample_entities,
            )

            # Should filter out low confidence relationship
            assert len(relationships) == 0

    @pytest.mark.asyncio
    async def test_extract_relationships_handles_invalid_json(self, extractor, sample_entities):
        """Test graceful handling of invalid JSON responses."""
        mock_response = "This is not valid JSON"

        with patch.object(extractor, "llm") as mock_llm:
            mock_llm.generate = AsyncMock(
                return_value=MagicMock(content=mock_response, provider="test", model="test")
            )

            relationships = await extractor.extract_relationships(
                text="Tim Cook is CEO of Apple Inc.",
                entities=sample_entities,
            )

            # Should return empty list, not raise exception
            assert relationships == []

    @pytest.mark.asyncio
    async def test_extract_relationships_skips_self_relationships(self, extractor):
        """Test that self-relationships are skipped."""
        entities = [
            Entity(id="e1", name="Apple", entity_type=EntityType.ORGANIZATION),
        ]

        mock_response = """
        [
            {"subject": "Apple", "relation": "RELATED_TO", "object": "Apple", "confidence": 0.9}
        ]
        """

        with patch.object(extractor, "llm") as mock_llm:
            mock_llm.generate = AsyncMock(
                return_value=MagicMock(content=mock_response, provider="test", model="test")
            )

            relationships = await extractor.extract_relationships(
                text="Apple is Apple.",
                entities=entities,
            )

            # Self-relationship should be filtered out
            assert len(relationships) == 0
