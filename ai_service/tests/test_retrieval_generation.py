"""
Unit tests for retrieval and generation modules.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from src.generation.synthesizer import AnswerSynthesizer
from src.knowledge_graph.models import ContentChunk, Entity, EntityType
from src.retrieval.hybrid_retriever import (
    HybridRetriever,
    HybridSearchResult,
    RetrievalSource,
    RetrievedContext,
)


class TestHybridRetriever:
    """Tests for HybridRetriever."""

    @pytest.fixture
    def lexical_retriever(self):
        """Create mock lexical retriever."""
        retriever = MagicMock()
        retriever.search = AsyncMock(
            return_value=[
                MagicMock(
                    chunk=ContentChunk(
                        id="l1",
                        content="Paris headquarters code FR-75 exact match",
                        embedding=[],
                        document_id="d0",
                        chunk_index=0,
                    ),
                    score=7.5,
                    document_id="d0",
                )
            ]
        )
        return retriever

    @pytest.fixture
    def vector_retriever(self):
        """Create mock vector retriever."""
        retriever = MagicMock()
        retriever.search = AsyncMock(
            return_value=[
                MagicMock(
                    chunk=ContentChunk(
                        id="c1",
                        content="Vector match",
                        embedding=[],
                        document_id="d1",
                        chunk_index=0,
                    ),
                    score=0.9,
                    document_id="d1",
                )
            ]
        )
        return retriever

    @pytest.fixture
    def graph_retriever(self):
        """Create mock graph retriever."""
        retriever = MagicMock()
        retriever.search_by_entity = AsyncMock(
            return_value=MagicMock(
                chunks=[
                    ContentChunk(
                        id="g1",
                        content="Graph match",
                        embedding=[],
                        document_id="d2",
                        chunk_index=0,
                    )
                ],
                entities=[Entity(id="e1", name="Paris", entity_type=EntityType.LOCATION)],
            )
        )
        return retriever

    @pytest.fixture
    def web_retriever(self):
        """Create mock web retriever."""
        retriever = MagicMock()
        retriever.is_configured = True
        retriever.search = AsyncMock(
            return_value=MagicMock(
                answer="Web answer",
                results=[
                    MagicMock(
                        title="Paris",
                        url="https://example.com/paris",
                        content="Paris web result",
                        score=0.8,
                        published_date="2026-01-01",
                    )
                ],
            )
        )
        return retriever

    @pytest.fixture
    def processor(self):
        """Create mock query processor."""
        mock_processor = MagicMock()
        mock_processor.process_query = AsyncMock(
            return_value={
                "original": "Where is Paris?",
                "alternatives": ["Paris location"],
                "keywords": ["paris", "location"],
                "entities": ["Paris"],
                "classification": {"intent": "factual"},
            }
        )
        mock_processor.rerank_results = AsyncMock(
            side_effect=lambda query, results, top_k=10: [
                MagicMock(
                    content=item["content"],
                    original_score=item["score"],
                    rerank_score=item["score"] + 0.05,
                    final_score=item["score"] + 0.05,
                    metadata=item["metadata"],
                )
                for item in results[:top_k]
            ]
        )
        return mock_processor

    @pytest.fixture
    def retriever(
        self,
        lexical_retriever,
        vector_retriever,
        graph_retriever,
        web_retriever,
        processor,
    ):
        """Create test retriever."""
        return HybridRetriever(
            lexical_retriever=lexical_retriever,
            vector_retriever=vector_retriever,
            graph_retriever=graph_retriever,
            web_retriever=web_retriever,
            processor=processor,
        )

    @pytest.mark.asyncio
    async def test_search_combinations(self, retriever, graph_retriever, web_retriever):
        """Test search with different enabled sources."""
        results = await retriever.search(
            "query",
            use_lexical=False,
            use_vector=True,
            use_graph=False,
            use_web=False,
        )

        assert len(results.contexts) == 1
        assert results.contexts[0].source == RetrievalSource.VECTOR
        graph_retriever.search_by_entity.assert_not_called()
        web_retriever.search.assert_not_called()

    @pytest.mark.asyncio
    async def test_search_includes_lexical_source(self, retriever):
        """Test hybrid search includes lexical candidates by default."""
        results = await retriever.search("Paris FR-75", use_graph=False, use_web=False, top_k=5)

        assert any(ctx.source == RetrievalSource.LEXICAL for ctx in results.contexts)
        lexical_context = next(ctx for ctx in results.contexts if ctx.source == RetrievalSource.LEXICAL)
        assert lexical_context.document_id == "d0"
        assert lexical_context.metadata["retrieval_source"] == "lexical"

    @pytest.mark.asyncio
    async def test_neural_search_uses_entity_hints_and_web_toggle(
        self, retriever, graph_retriever, web_retriever
    ):
        """Test neural search uses entity hints and respects web toggle."""
        results = await retriever.search_neural(
            "Where is Paris?",
            expand=True,
            rerank=True,
            use_web=False,
            top_k=3,
        )

        assert results.contexts
        graph_retriever.search_by_entity.assert_called()
        first_call = graph_retriever.search_by_entity.call_args_list[0]
        assert first_call.kwargs["entity_name"] == "Paris"
        web_retriever.search.assert_not_called()

    @pytest.mark.asyncio
    async def test_deduplicate_keeps_distinct_support(self, retriever):
        """Test dedupe keeps non-identical chunks that share some vocabulary."""
        contexts = [
            RetrievedContext(
                content="Paris is the capital of France.",
                source=RetrievalSource.VECTOR,
                score=0.9,
                chunk_id="c1",
            ),
            RetrievedContext(
                content="Paris is the capital of France and a major European city.",
                source=RetrievalSource.GRAPH,
                score=0.85,
                chunk_id="c2",
            ),
        ]

        deduped = retriever._deduplicate_and_rank(contexts, top_k=5)
        assert len(deduped) == 2

    def test_rrf_merges_same_chunk_across_sources(self, retriever):
        """Test RRF fusion merges the same chunk retrieved by multiple sources."""
        lexical = RetrievedContext(
            content="Paris exact lexical hit",
            source=RetrievalSource.LEXICAL,
            score=1.0,
            chunk_id="shared-chunk",
            document_id="d1",
            metadata={"original_score": 7.5, "retrieval_source": "lexical"},
        )
        vector = RetrievedContext(
            content="Paris exact lexical hit",
            source=RetrievalSource.VECTOR,
            score=0.8,
            chunk_id="shared-chunk",
            document_id="d1",
            metadata={"original_score": 0.92, "retrieval_source": "vector"},
        )

        fused = retriever._fuse_ranked_contexts(
            {
                RetrievalSource.LEXICAL: [lexical],
                RetrievalSource.VECTOR: [vector],
            }
        )

        assert len(fused) == 1
        assert fused[0].metadata["fusion_strategy"] == "rrf"
        assert fused[0].metadata["matched_sources"] == ["lexical", "vector"]
        assert fused[0].metadata["rrf_contributions"]["lexical"] > 0
        assert fused[0].metadata["rrf_contributions"]["vector"] > 0


class TestAnswerSynthesizer:
    """Tests for AnswerSynthesizer."""

    @pytest.fixture
    def llm(self):
        """Create mock LLM."""
        mock_llm = MagicMock()
        mock_llm.generate = AsyncMock(
            return_value=MagicMock(
                content="Paris is the capital of France [1]. It has a population of roughly 2M [2].",
                model="test-model",
            )
        )
        return mock_llm

    @pytest.fixture
    def synthesizer(self, llm):
        """Create synthesizer."""
        return AnswerSynthesizer(llm=llm)

    @pytest.mark.asyncio
    async def test_synthesize_with_grounded_citations(self, synthesizer):
        """Test answer generation with citation grounding metadata."""
        search_result = HybridSearchResult(
            query="Where is Paris?",
            contexts=[
                RetrievedContext(
                    content="Paris is the capital of France.",
                    source=RetrievalSource.VECTOR,
                    score=0.9,
                    document_id="d1",
                    chunk_id="c1",
                    metadata={"original_score": 0.9},
                ),
                RetrievedContext(
                    content="It has a population of roughly 2M people.",
                    source=RetrievalSource.WEB,
                    score=0.8,
                    url="https://example.com/paris",
                    metadata={"title": "Paris", "original_score": 0.8, "rerank_score": 0.88},
                ),
            ],
            web_answer="Web answer",
        )

        response = await synthesizer.synthesize("Where is Paris?", search_result)

        assert response.answer.startswith("Paris is the capital of France")
        assert response.grounded is True
        assert response.answer_mode == "grounded"
        assert len(response.citations) == 2
        assert response.citations[0].document_id == "d1"
        assert response.citations[1].url == "https://example.com/paris"
        assert response.citations[1].source_title == "Paris"
        assert response.citations[1].rerank_score == pytest.approx(0.88)

    def test_prepare_context_groups_workspace_and_web_sources(self, synthesizer):
        """Test context formatting separates workspace and web evidence."""
        context_text, citations = synthesizer._prepare_context(
            [
                RetrievedContext(
                    content="Workspace fact.",
                    source=RetrievalSource.VECTOR,
                    score=0.9,
                    document_id="d1",
                    chunk_id="c1",
                    metadata={"original_score": 0.9},
                ),
                RetrievedContext(
                    content="Web fact.",
                    source=RetrievalSource.WEB,
                    score=0.7,
                    url="https://example.com",
                    metadata={"original_score": 0.7},
                ),
            ]
        )

        assert "WORKSPACE SOURCES:" in context_text
        assert "WEB SOURCES:" in context_text
        assert len(citations) == 2

    @pytest.mark.asyncio
    async def test_synthesize_returns_no_support_in_strict_mode(self, synthesizer):
        """Test strict grounding returns no-support answer without context."""
        response = await synthesizer.synthesize(
            "Unknown question",
            HybridSearchResult(query="Unknown question"),
            strict_grounding=True,
        )

        assert response.grounded is False
        assert response.answer_mode == "no_support"
        assert response.citations == []

    @pytest.mark.asyncio
    async def test_cache_key_separates_grounding_modes(self, synthesizer, llm):
        """Test answer cache does not mix strict and non-strict requests."""
        search_result = HybridSearchResult(
            query="Where is Paris?",
            contexts=[
                RetrievedContext(
                    content="Paris is the capital of France.",
                    source=RetrievalSource.VECTOR,
                    score=0.9,
                    document_id="d1",
                    chunk_id="c1",
                    metadata={"original_score": 0.9},
                )
            ],
        )

        await synthesizer.synthesize(
            "Where is Paris?",
            search_result,
            strict_grounding=False,
        )
        await synthesizer.synthesize(
            "Where is Paris?",
            search_result,
            strict_grounding=True,
        )

        assert llm.generate.await_count == 2
