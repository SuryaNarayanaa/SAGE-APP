"""
Unit tests for retrieval and generation modules.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.generation.synthesizer import AnswerSynthesizer
from src.knowledge_graph.models import ContentChunk
from src.retrieval.hybrid_retriever import HybridRetriever, RetrievalSource


class TestHybridRetriever:
    """Tests for HybridRetriever."""

    @pytest.fixture
    def retriever(self):
        """Create test retriever."""
        return HybridRetriever(
            vector_retriever=AsyncMock(),
            graph_retriever=AsyncMock(),
            web_retriever=AsyncMock(),
        )

    @pytest.mark.asyncio
    async def test_search_combinations(self, retriever):
        """Test search with different enabled sources."""
        # Setup mocks
        retriever.vector_retriever.search.return_value = [
            MagicMock(
                chunk=ContentChunk(
                    id="c1", content="Vector match", embedding=[], document_id="d1", chunk_index=0
                ),
                score=0.9,
            )
        ]
        retriever.graph_retriever.search.return_value = []
        retriever.web_retriever.search.return_value = MagicMock(results=[])

        # Test vector only
        results = await retriever.search("query", sources=[RetrievalSource.VECTOR])
        assert len(results.results) == 1
        assert results.results[0].source == RetrievalSource.VECTOR
        retriever.graph_retriever.search.assert_not_called()

        # Test all sources
        await retriever.search(
            "query", sources=[RetrievalSource.VECTOR, RetrievalSource.GRAPH, RetrievalSource.WEB]
        )
        retriever.graph_retriever.search.assert_called()
        retriever.web_retriever.search.assert_called()


class TestAnswerSynthesizer:
    """Tests for AnswerSynthesizer."""

    @pytest.fixture
    def synthesizer(self):
        """Create synthesizer."""
        return AnswerSynthesizer()

    @pytest.mark.asyncio
    async def test_synthesize_with_citations(self, synthesizer):
        """Test answer generation with citation parsing."""

        # Mock retrieved context
        context = [
            MagicMock(
                content="Paris is the capital of France.",
                source=RetrievalSource.VECTOR,
                score=0.9,
                document_id="d1",
            ),
            MagicMock(
                content="It has a population of 2M.",
                source=RetrievalSource.WEB,
                score=0.8,
                url="http://paris.com",
            ),
        ]

        # Mock LLM response with citations
        llm_response = "Paris is the capital of France [1]. It has 2M people [2]."

        with patch("src.generation.synthesizer.llm_client") as mock_llm:
            mock_llm.generate.return_value = MagicMock(content=llm_response)

            response = await synthesizer.synthesize("Where is Paris?", context)

            assert response.answer == llm_response
            assert len(response.citations) == 2
            assert response.citations[0].index == 1
            assert response.citations[0].document_id == "d1"
            assert response.citations[1].url == "http://paris.com"
