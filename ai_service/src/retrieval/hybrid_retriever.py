"""
Hybrid retriever that combines multiple retrieval strategies.
Merges results from lexical, vector, graph, and web search.
"""

import asyncio
import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from ..config.settings import settings
from ..knowledge_graph.models import Entity
from ..utils.cache import cache_manager
from .graph_search import GraphSearchRetriever
from .graph_search import graph_retriever as default_graph_retriever
from .lexical_search import LexicalSearchRetriever
from .lexical_search import lexical_retriever as default_lexical_retriever
from .query_enhancement import QueryProcessor, query_processor
from .vector_search import VectorSearchRetriever
from .vector_search import vector_retriever as default_vector_retriever
from .web_search import WebSearchRetriever
from .web_search import web_retriever as default_web_retriever

logger = logging.getLogger(__name__)


class RetrievalSource(str, Enum):
    """Source of retrieved content."""

    LEXICAL = "lexical"
    VECTOR = "vector"
    GRAPH = "graph"
    WEB = "web"


@dataclass
class RetrievedContext:
    """A piece of retrieved context with source attribution."""

    content: str
    source: RetrievalSource
    score: float
    metadata: dict = field(default_factory=dict)

    # Citation information
    document_id: Optional[str] = None
    chunk_id: Optional[str] = None
    page_number: Optional[int] = None
    timestamp_start: Optional[float] = None
    timestamp_end: Optional[float] = None
    url: Optional[str] = None

    @property
    def source_score(self) -> float:
        """Return the pre-rerank retrieval score when available."""
        return float(self.metadata.get("original_score", self.score))

    @property
    def rerank_score(self) -> Optional[float]:
        """Return the reranker score when available."""
        value = self.metadata.get("rerank_score")
        return float(value) if value is not None else None


@dataclass
class HybridSearchResult:
    """Combined result from hybrid retrieval."""

    query: str
    contexts: list[RetrievedContext] = field(default_factory=list)
    entities: list[Entity] = field(default_factory=list)
    web_answer: Optional[str] = None

    @property
    def total_contexts(self) -> int:
        return len(self.contexts)

    def get_contexts_by_source(self, source: RetrievalSource) -> list[RetrievedContext]:
        return [c for c in self.contexts if c.source == source]

    def get_combined_text(self, max_contexts: int = 10) -> str:
        """Get combined text from top contexts for LLM."""
        texts = []
        for i, ctx in enumerate(self.contexts[:max_contexts]):
            source_info = f"[{i + 1}] ({ctx.source.value})"
            if ctx.page_number:
                source_info += f" Page {ctx.page_number}"
            if ctx.url:
                source_info += f" {ctx.url}"
            texts.append(f"{source_info}:\n{ctx.content}")
        return "\n\n".join(texts)


class HybridRetriever:
    """
    Combines multiple retrieval strategies for comprehensive search.
    Merges and ranks results from lexical, vector, graph, and web search.
    """

    def __init__(
        self,
        lexical_retriever_arg: Optional[LexicalSearchRetriever] = None,
        vector_retriever_arg: Optional[VectorSearchRetriever] = None,
        graph_retriever_arg: Optional[GraphSearchRetriever] = None,
        web_retriever_arg: Optional[WebSearchRetriever] = None,
        lexical_retriever: Optional[LexicalSearchRetriever] = None,
        vector_retriever: Optional[VectorSearchRetriever] = None,
        graph_retriever: Optional[GraphSearchRetriever] = None,
        web_retriever: Optional[WebSearchRetriever] = None,
        processor: Optional[QueryProcessor] = None,
        lexical_weight: Optional[float] = None,
        vector_weight: Optional[float] = None,
        graph_weight: Optional[float] = None,
        web_weight: Optional[float] = None,
    ):
        """
        Initialize hybrid retriever.

        Args:
            lexical_retriever_arg: Lexical search instance
            vector_retriever_arg: Vector search instance
            graph_retriever_arg: Graph search instance
            web_retriever_arg: Web search instance
            processor: Query processor instance
            lexical_weight: Weight for lexical results
            vector_weight: Weight for vector results
            graph_weight: Weight for graph results
            web_weight: Weight for web results
        """
        self.lexical = lexical_retriever_arg or lexical_retriever or default_lexical_retriever
        self.vector = vector_retriever_arg or vector_retriever or default_vector_retriever
        self.graph = graph_retriever_arg or graph_retriever or default_graph_retriever
        self.web = web_retriever_arg or web_retriever or default_web_retriever
        self.processor = processor or query_processor

        self.lexical_weight = lexical_weight or settings.hybrid_weight_lexical
        self.vector_weight = vector_weight or settings.hybrid_weight_vector
        self.graph_weight = graph_weight or settings.hybrid_weight_graph
        self.web_weight = web_weight or settings.hybrid_weight_web
        self.fusion_k = settings.hybrid_fusion_k

    async def search(
        self,
        query: str,
        use_lexical: bool = True,
        use_vector: bool = True,
        use_graph: bool = True,
        use_web: bool = True,
        entity_hints: Optional[list[str]] = None,
        document_ids: Optional[list[str]] = None,
        top_k: int = 10,
    ) -> HybridSearchResult:
        """
        Perform hybrid search across all sources.

        Args:
            query: Search query
            use_lexical: Enable lexical search
            use_vector: Enable vector search
            use_graph: Enable graph search
            use_web: Enable web search
            entity_hints: Known entities to focus graph search
            document_ids: Filter to specific documents
            top_k: Total results to return

        Returns:
            HybridSearchResult with merged results
        """
        cache_filters = {
            "use_lexical": use_lexical,
            "use_vector": use_vector,
            "use_graph": use_graph,
            "use_web": use_web,
            "document_ids": sorted(document_ids or []),
            "entity_hints": sorted(entity_hints or []),
            "top_k": top_k,
        }
        cached = await cache_manager.queries.get(query, "hybrid", cache_filters)
        if cached:
            return self._deserialize_result(cached)

        result = HybridSearchResult(query=query)
        source_contexts: dict[RetrievalSource, list[RetrievedContext]] = defaultdict(list)

        # Lexical search
        if use_lexical:
            try:
                lexical_results = await self.lexical.search(
                    query=query, top_k=top_k, document_ids=document_ids
                )
                lexical_max_score = max((lr.score for lr in lexical_results), default=1.0)

                for lr in lexical_results:
                    normalized_score = lr.score / lexical_max_score if lexical_max_score else 0.0
                    ctx = RetrievedContext(
                        content=lr.chunk.content,
                        source=RetrievalSource.LEXICAL,
                        score=normalized_score * self.lexical_weight,
                        document_id=lr.document_id,
                        chunk_id=lr.chunk.id,
                        page_number=lr.chunk.page_number,
                        timestamp_start=lr.chunk.timestamp_start,
                        timestamp_end=lr.chunk.timestamp_end,
                        metadata={
                            "original_score": lr.score,
                            "source_score": lr.score,
                            "normalized_score": normalized_score,
                            "retrieval_source": RetrievalSource.LEXICAL.value,
                        },
                    )
                    source_contexts[RetrievalSource.LEXICAL].append(ctx)
            except Exception as e:
                logger.error(f"Lexical search failed: {e}")

        # Vector search
        if use_vector:
            try:
                vector_results = await self.vector.search(
                    query=query, top_k=top_k, document_ids=document_ids
                )

                for vr in vector_results:
                    ctx = RetrievedContext(
                        content=vr.chunk.content,
                        source=RetrievalSource.VECTOR,
                        score=vr.score * self.vector_weight,
                        document_id=vr.document_id,
                        chunk_id=vr.chunk.id,
                        page_number=vr.chunk.page_number,
                        timestamp_start=vr.chunk.timestamp_start,
                        timestamp_end=vr.chunk.timestamp_end,
                        metadata={
                            "original_score": vr.score,
                            "source_score": vr.score,
                            "retrieval_source": RetrievalSource.VECTOR.value,
                        },
                    )
                    source_contexts[RetrievalSource.VECTOR].append(ctx)
            except Exception as e:
                logger.error(f"Vector search failed: {e}")

        # Graph search
        if use_graph:
            try:
                # Use entity hints if provided, otherwise extract from query
                entities_to_search = entity_hints or [query]

                for entity in entities_to_search[:3]:  # Limit entity searches
                    graph_results = await self.graph.search_by_entity(
                        entity_name=entity, include_related=True
                    )
                    graph_score = self._score_graph_entity_match(entity, graph_results.entities)

                    for chunk in graph_results.chunks:
                        ctx = RetrievedContext(
                            content=chunk.content,
                            source=RetrievalSource.GRAPH,
                            score=graph_score * self.graph_weight,
                            document_id=chunk.document_id,
                            chunk_id=chunk.id,
                            page_number=chunk.page_number,
                            timestamp_start=chunk.timestamp_start,
                            timestamp_end=chunk.timestamp_end,
                            metadata={
                                "entity": entity,
                                "original_score": graph_score,
                                "source_score": graph_score,
                                "retrieval_source": RetrievalSource.GRAPH.value,
                            },
                        )
                        source_contexts[RetrievalSource.GRAPH].append(ctx)

                    result.entities.extend(graph_results.entities)
            except Exception as e:
                logger.error(f"Graph search failed: {e}")

        # Web search
        if use_web and self.web.is_configured:
            try:
                web_results = await self.web.search(query=query, max_results=5, include_answer=True)

                result.web_answer = web_results.answer

                for wr in web_results.results:
                    ctx = RetrievedContext(
                        content=wr.content,
                        source=RetrievalSource.WEB,
                        score=wr.score * self.web_weight if wr.score else 0.5 * self.web_weight,
                        url=wr.url,
                        metadata={
                            "title": wr.title,
                            "published_date": wr.published_date,
                            "original_score": wr.score or 0.5,
                            "source_score": wr.score or 0.5,
                            "retrieval_source": RetrievalSource.WEB.value,
                        },
                    )
                    source_contexts[RetrievalSource.WEB].append(ctx)
            except Exception as e:
                logger.error(f"Web search failed: {e}")

        # Fuse source-ranked candidates using Reciprocal Rank Fusion (RRF)
        fused_contexts = self._fuse_ranked_contexts(source_contexts)
        result.contexts = self._deduplicate_and_rank(fused_contexts, top_k)

        # Deduplicate entities
        unique_entities = {e.id: e for e in result.entities}
        result.entities = list(unique_entities.values())

        logger.info(
            f"Hybrid search completed: {len(result.contexts)} contexts, "
            f"{len(result.entities)} entities using rrf fusion"
        )

        await cache_manager.queries.set(
            query,
            self._serialize_result(result),
            "hybrid",
            cache_filters,
        )
        return result

    def _candidate_key(self, context: RetrievedContext) -> str:
        """Build a stable identity key for a retrieved context."""
        if context.chunk_id:
            return f"chunk:{context.chunk_id}"
        if context.url:
            return f"url:{context.url}"
        normalized = " ".join(context.content.lower().split())
        return f"text:{normalized[:300]}"

    def _source_weight(self, source: RetrievalSource) -> float:
        """Return the configured source weight for fusion."""
        if source == RetrievalSource.LEXICAL:
            return self.lexical_weight
        if source == RetrievalSource.VECTOR:
            return self.vector_weight
        if source == RetrievalSource.GRAPH:
            return self.graph_weight
        return self.web_weight

    def _fuse_ranked_contexts(
        self, source_contexts: dict[RetrievalSource, list[RetrievedContext]]
    ) -> list[RetrievedContext]:
        """Fuse per-source ranked candidates with weighted Reciprocal Rank Fusion."""
        if not source_contexts:
            return []

        fused_by_key: dict[str, RetrievedContext] = {}

        for source, contexts in source_contexts.items():
            source_weight = self._source_weight(source)
            for rank, context in enumerate(contexts, start=1):
                candidate_key = self._candidate_key(context)
                rank_score = source_weight / (self.fusion_k + rank)

                context.metadata = {
                    **context.metadata,
                    "source_rank": rank,
                    "source_weight": source_weight,
                    "fusion_strategy": "rrf",
                }

                if candidate_key not in fused_by_key:
                    fused_by_key[candidate_key] = RetrievedContext(
                        content=context.content,
                        source=context.source,
                        score=rank_score,
                        metadata={
                            **context.metadata,
                            "matched_sources": [source.value],
                            "rrf_score": rank_score,
                            "rrf_contributions": {source.value: rank_score},
                        },
                        document_id=context.document_id,
                        chunk_id=context.chunk_id,
                        page_number=context.page_number,
                        timestamp_start=context.timestamp_start,
                        timestamp_end=context.timestamp_end,
                        url=context.url,
                    )
                    continue

                fused = fused_by_key[candidate_key]
                fused.score += rank_score
                contributions = dict(fused.metadata.get("rrf_contributions", {}))
                contributions[source.value] = rank_score
                matched_sources = set(fused.metadata.get("matched_sources", []))
                matched_sources.add(source.value)

                # Prefer the highest source score metadata for citation display.
                if context.source_score > fused.source_score:
                    fused.content = context.content
                    fused.source = context.source
                    fused.document_id = context.document_id
                    fused.chunk_id = context.chunk_id
                    fused.page_number = context.page_number
                    fused.timestamp_start = context.timestamp_start
                    fused.timestamp_end = context.timestamp_end
                    fused.url = context.url

                fused.metadata.update(
                    {
                        "matched_sources": sorted(matched_sources),
                        "rrf_score": fused.score,
                        "rrf_contributions": contributions,
                    }
                )

        return sorted(fused_by_key.values(), key=lambda ctx: ctx.score, reverse=True)

    def _deduplicate_and_rank(
        self, contexts: list[RetrievedContext], top_k: int
    ) -> list[RetrievedContext]:
        """
        Deduplicate and rank contexts by score.

        Uses multiple strategies to detect duplicates:
        1. Exact content match (normalized)
        2. High overlap in content (via word-hash buckets - O(n) instead of O(n²))
        3. Same chunk_id

        Args:
            contexts: All retrieved contexts
            top_k: Number to return

        Returns:
            Ranked and deduplicated contexts
        """
        if not contexts:
            return []

        # Sort by score first so we keep the highest-scored version of duplicates
        sorted_contexts = sorted(contexts, key=lambda x: x.score, reverse=True)

        seen_chunk_ids: set[str] = set()
        seen_fingerprints: set[str] = set()
        unique_contexts: list[RetrievedContext] = []

        def normalize_content(text: str) -> str:
            """Normalize content for comparison."""
            return " ".join(text.lower().split())

        def get_word_set(text: str) -> set[str]:
            """Get a normalized word set for similarity checks."""
            return set(normalize_content(text).split())

        def is_near_duplicate(left: str, right: str) -> bool:
            """Check near-duplicate content using Jaccard overlap."""
            left_words = get_word_set(left[:750])
            right_words = get_word_set(right[:750])
            if not left_words or not right_words:
                return False

            overlap = len(left_words & right_words)
            union = len(left_words | right_words)
            return union > 0 and (overlap / union) >= 0.9

        for ctx in sorted_contexts:
            # Skip if we've seen this exact chunk before
            if ctx.chunk_id and ctx.chunk_id in seen_chunk_ids:
                continue

            # Create fingerprint from normalized content
            normalized = normalize_content(ctx.content)
            fingerprint = normalized[:300]

            # Skip if exact fingerprint match
            if fingerprint in seen_fingerprints:
                continue

            if any(is_near_duplicate(ctx.content, existing.content) for existing in unique_contexts):
                continue

            # Not a duplicate, add it
            if ctx.chunk_id:
                seen_chunk_ids.add(ctx.chunk_id)
            seen_fingerprints.add(fingerprint)
            unique_contexts.append(ctx)

        return unique_contexts[:top_k]

    async def search_with_reranking(
        self,
        query: str,
        top_k: int = 10,
        rerank_top_n: int = 20,
        document_ids: Optional[list[str]] = None,
    ) -> HybridSearchResult:
        """
        Search with reranking of initial results.

        Args:
            query: Search query
            top_k: Final results to return
            rerank_top_n: Initial results to consider
            document_ids: Filter to specific documents

        Returns:
            Reranked search results
        """
        # Get initial results
        initial = await self.search(query, top_k=rerank_top_n, document_ids=document_ids)

        if not initial.contexts:
            return initial

        # Convert contexts to dict for reranker
        context_dicts = [
            {
                "content": c.content,
                "score": c.score,
                "metadata": {
                    "source": c.source,
                    "document_id": c.document_id,
                    "chunk_id": c.chunk_id,
                    "page_number": c.page_number,
                    "url": c.url,
                    "timestamp_start": c.timestamp_start,
                    "timestamp_end": c.timestamp_end,
                    "context_metadata": c.metadata,
                },
            }
            for c in initial.contexts
        ]

        # Rerank
        reranked = await self.processor.rerank_results(query, context_dicts, top_k=top_k)

        # Convert back to RetrievedContext
        new_contexts = [
            RetrievedContext(
                content=r.content,
                source=r.metadata["source"],
                score=r.final_score,
                document_id=r.metadata["document_id"],
                chunk_id=r.metadata["chunk_id"],
                page_number=r.metadata["page_number"],
                url=r.metadata["url"],
                timestamp_start=r.metadata["timestamp_start"],
                timestamp_end=r.metadata["timestamp_end"],
                metadata={
                    **json.loads(json.dumps(r.metadata.get("context_metadata", {}))),
                    "rerank_score": r.rerank_score,
                    "original_score": r.original_score,
                },
            )
            for r in reranked
        ]

        initial.contexts = new_contexts
        return initial

    async def search_neural(
        self,
        query: str,
        expand: bool = True,
        rerank: bool = True,
        use_lexical: bool = True,
        use_vector: bool = True,
        use_graph: bool = True,
        use_web: bool = True,
        document_ids: Optional[list[str]] = None,
        top_k: int = 10,
    ) -> HybridSearchResult:
        """
        Perform a neural search with query expansion and reranking.

        Args:
            query: User query
            expand: Enable query expansion
            rerank: Enable reranking
            use_lexical: Enable lexical search
            use_vector: Enable vector search
            use_graph: Enable graph search
            use_web: Enable web search
            document_ids: Filter to specific documents
            top_k: Number of results

        Returns:
            Enhanced search results
        """
        # 1. Process and expand query
        cache_filters = {
            "expand": expand,
            "rerank": rerank,
            "use_lexical": use_lexical,
            "use_vector": use_vector,
            "use_graph": use_graph,
            "use_web": use_web,
            "document_ids": sorted(document_ids or []),
            "top_k": top_k,
        }
        cached = await cache_manager.queries.get(query, "neural", cache_filters)
        if cached:
            return self._deserialize_result(cached)

        processed = await self.processor.process_query(query, expand=expand)
        all_queries = [query] + processed["alternatives"]
        entity_hints = processed["entities"] or processed["keywords"][:3]

        # 2. Parallel search for all queries
        search_tasks = [
            self.search(
                q,
                use_lexical=use_lexical,
                use_vector=use_vector,
                use_graph=use_graph,
                use_web=use_web,
                entity_hints=entity_hints,
                document_ids=document_ids,
                top_k=top_k,
            )
            for q in all_queries
        ]
        results = await asyncio.gather(*search_tasks)

        # 3. Merge results
        merged_result = HybridSearchResult(query=query)
        all_contexts = []
        all_entities = []

        for r in results:
            all_contexts.extend(r.contexts)
            all_entities.extend(r.entities)
            if r.web_answer and not merged_result.web_answer:
                merged_result.web_answer = r.web_answer

        # 4. Deduplicate and initial ranking
        merged_result.contexts = self._deduplicate_and_rank(
            all_contexts, top_k=top_k * 2 if rerank else top_k
        )

        # Deduplicate entities
        unique_entities = {e.id: e for e in all_entities}
        merged_result.entities = list(unique_entities.values())

        # 5. Rerank if requested
        if rerank and merged_result.contexts:
            context_dicts = [
                {
                    "content": c.content,
                    "score": c.score,
                    "metadata": {
                        "source": c.source,
                        "document_id": c.document_id,
                        "chunk_id": c.chunk_id,
                        "page_number": c.page_number,
                        "url": c.url,
                        "timestamp_start": c.timestamp_start,
                        "timestamp_end": c.timestamp_end,
                        "context_metadata": c.metadata,
                    },
                }
                for c in merged_result.contexts
            ]

            reranked = await self.processor.rerank_results(query, context_dicts, top_k=top_k)

            merged_result.contexts = [
                RetrievedContext(
                    content=r.content,
                    source=r.metadata["source"],
                    score=r.final_score,
                    document_id=r.metadata["document_id"],
                    chunk_id=r.metadata["chunk_id"],
                    page_number=r.metadata["page_number"],
                    url=r.metadata["url"],
                    timestamp_start=r.metadata["timestamp_start"],
                    timestamp_end=r.metadata["timestamp_end"],
                    metadata={
                        **json.loads(json.dumps(r.metadata.get("context_metadata", {}))),
                        "rerank_score": r.rerank_score,
                        "original_score": r.original_score,
                    },
                )
                for r in reranked
            ]

        await cache_manager.queries.set(
            query,
            self._serialize_result(merged_result),
            "neural",
            cache_filters,
        )

        return merged_result

    def _score_graph_entity_match(
        self, entity_hint: str, matched_entities: list[Entity]
    ) -> float:
        """Compute a graph retrieval score based on entity match strength."""
        normalized_hint = entity_hint.strip().lower()
        if not normalized_hint:
            return settings.similarity_threshold

        best_score = 0.55
        for entity in matched_entities:
            name = entity.name.lower()
            aliases = [alias.lower() for alias in entity.aliases]
            if normalized_hint == name or normalized_hint in aliases:
                best_score = max(best_score, 1.0)
            elif normalized_hint in name or name in normalized_hint:
                best_score = max(best_score, 0.85)
            elif any(normalized_hint in alias or alias in normalized_hint for alias in aliases):
                best_score = max(best_score, 0.75)
        return best_score

    def _serialize_result(self, result: HybridSearchResult) -> dict:
        """Serialize a search result for cache storage."""
        return {
            "query": result.query,
            "contexts": [
                {
                    "content": ctx.content,
                    "source": ctx.source.value,
                    "score": ctx.score,
                    "metadata": ctx.metadata,
                    "document_id": ctx.document_id,
                    "chunk_id": ctx.chunk_id,
                    "page_number": ctx.page_number,
                    "timestamp_start": ctx.timestamp_start,
                    "timestamp_end": ctx.timestamp_end,
                    "url": ctx.url,
                }
                for ctx in result.contexts
            ],
            "entities": [entity.model_dump(mode="json") for entity in result.entities],
            "web_answer": result.web_answer,
        }

    def _deserialize_result(self, payload: dict) -> HybridSearchResult:
        """Deserialize cached search results."""
        return HybridSearchResult(
            query=payload["query"],
            contexts=[
                RetrievedContext(
                    content=item["content"],
                    source=RetrievalSource(item["source"]),
                    score=item["score"],
                    metadata=json.loads(json.dumps(item.get("metadata", {}))),
                    document_id=item.get("document_id"),
                    chunk_id=item.get("chunk_id"),
                    page_number=item.get("page_number"),
                    timestamp_start=item.get("timestamp_start"),
                    timestamp_end=item.get("timestamp_end"),
                    url=item.get("url"),
                )
                for item in payload.get("contexts", [])
            ],
            entities=[Entity.model_validate(entity) for entity in payload.get("entities", [])],
            web_answer=payload.get("web_answer"),
        )


# Default instance
hybrid_retriever = HybridRetriever()
