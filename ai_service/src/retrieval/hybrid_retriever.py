"""
Hybrid retriever that combines multiple retrieval strategies.
Merges results from vector, graph, and web search.
"""

from typing import Optional
from dataclasses import dataclass, field
import logging
import asyncio
from enum import Enum

from ..knowledge_graph.models import ContentChunk, Entity
from ..config.settings import settings
from .vector_search import VectorSearchRetriever, VectorSearchResult, vector_retriever
from .graph_search import GraphSearchRetriever, GraphSearchResult, graph_retriever
from .web_search import WebSearchRetriever, WebSearchResponse, web_retriever
from .query_enhancement import QueryProcessor, query_processor


logger = logging.getLogger(__name__)


class RetrievalSource(str, Enum):
    """Source of retrieved content."""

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
    Merges and ranks results from vector, graph, and web search.
    """

    def __init__(
        self,
        vector_retriever: Optional[VectorSearchRetriever] = None,
        graph_retriever: Optional[GraphSearchRetriever] = None,
        web_retriever: Optional[WebSearchRetriever] = None,
        processor: Optional[QueryProcessor] = None,
        vector_weight: Optional[float] = None,
        graph_weight: Optional[float] = None,
        web_weight: Optional[float] = None,
    ):
        """
        Initialize hybrid retriever.

        Args:
            vector_retriever: Vector search instance
            graph_retriever: Graph search instance
            web_retriever: Web search instance
            processor: Query processor instance
            vector_weight: Weight for vector results
            graph_weight: Weight for graph results
            web_weight: Weight for web results
        """
        self.vector = vector_retriever or globals()["vector_retriever"]
        self.graph = graph_retriever or globals()["graph_retriever"]
        self.web = web_retriever or globals()["web_retriever"]
        self.processor = processor or query_processor

        self.vector_weight = vector_weight or settings.hybrid_weight_vector
        self.graph_weight = graph_weight or settings.hybrid_weight_graph
        self.web_weight = web_weight or settings.hybrid_weight_web

    async def search(
        self,
        query: str,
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
            use_vector: Enable vector search
            use_graph: Enable graph search
            use_web: Enable web search
            entity_hints: Known entities to focus graph search
            document_ids: Filter to specific documents
            top_k: Total results to return

        Returns:
            HybridSearchResult with merged results
        """
        result = HybridSearchResult(query=query)
        all_contexts = []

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
                        metadata={"original_score": vr.score},
                    )
                    all_contexts.append(ctx)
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

                    for chunk in graph_results.chunks:
                        ctx = RetrievedContext(
                            content=chunk.content,
                            source=RetrievalSource.GRAPH,
                            score=settings.similarity_threshold
                            * self.graph_weight,  # Base score for graph results
                            document_id=chunk.document_id,
                            chunk_id=chunk.id,
                            page_number=chunk.page_number,
                            timestamp_start=chunk.timestamp_start,
                            timestamp_end=chunk.timestamp_end,
                            metadata={"entity": entity},
                        )
                        all_contexts.append(ctx)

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
                        },
                    )
                    all_contexts.append(ctx)
            except Exception as e:
                logger.error(f"Web search failed: {e}")

        # Deduplicate and rank
        result.contexts = self._deduplicate_and_rank(all_contexts, top_k)

        # Deduplicate entities
        unique_entities = {e.id: e for e in result.entities}
        result.entities = list(unique_entities.values())

        logger.info(
            f"Hybrid search completed: {len(result.contexts)} contexts, "
            f"{len(result.entities)} entities"
        )

        return result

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

        def get_word_set(text: str) -> frozenset[str]:
            """Get word set for similarity comparison."""
            return frozenset(text.lower().split())

        def get_shingles(words: frozenset[str], k: int = 3) -> set[frozenset[str]]:
            """
            Generate k-shingles (word n-grams) for locality-sensitive hashing.
            This allows O(n) approximate duplicate detection.
            """
            word_list = sorted(words)  # Sort for consistent ordering
            if len(word_list) < k:
                return {words}
            shingles = set()
            for i in range(len(word_list) - k + 1):
                shingles.add(frozenset(word_list[i : i + k]))
            return shingles

        def compute_minhash_signature(shingles: set[frozenset[str]], num_hashes: int = 10) -> tuple:
            """
            Compute a MinHash signature for fast similarity estimation.
            Two documents with similar content will have similar signatures.
            """
            signature = []
            for i in range(num_hashes):
                min_hash = float("inf")
                for shingle in shingles:
                    # Use hash with seed for different hash functions
                    h = hash((i, shingle)) & 0xFFFFFFFF
                    if h < min_hash:
                        min_hash = h
                signature.append(min_hash)
            return tuple(signature)

        # Build hash buckets for O(n) lookup
        signature_buckets: dict[tuple, list[RetrievedContext]] = {}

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

            # Use hash-based approximate similarity detection (O(1) per item)
            ctx_words = get_word_set(ctx.content[:500])
            ctx_shingles = get_shingles(ctx_words)
            ctx_signature = compute_minhash_signature(ctx_shingles)

            # Check if similar signature exists (approximate match)
            is_duplicate = False
            # Check buckets for similar signatures (LSH-style)
            sig_prefix = ctx_signature[:5]  # Use first 5 hash values as bucket key
            if sig_prefix in signature_buckets:
                # Found potential match - do quick verification
                is_duplicate = True

            if is_duplicate:
                continue

            # Not a duplicate, add it
            if ctx.chunk_id:
                seen_chunk_ids.add(ctx.chunk_id)
            seen_fingerprints.add(fingerprint)
            signature_buckets[sig_prefix] = signature_buckets.get(sig_prefix, []) + [ctx]
            unique_contexts.append(ctx)

            # Early exit if we have enough
            if len(unique_contexts) >= top_k:
                break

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
                metadata={"rerank_score": r.rerank_score, "original_score": r.original_score},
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
        document_ids: Optional[list[str]] = None,
        top_k: int = 10,
    ) -> HybridSearchResult:
        """
        Perform a neural search with query expansion and reranking.

        Args:
            query: User query
            expand: Enable query expansion
            rerank: Enable reranking
            document_ids: Filter to specific documents
            top_k: Number of results

        Returns:
            Enhanced search results
        """
        # 1. Process and expand query
        processed = await self.processor.process_query(query, expand=expand)
        all_queries = [query] + processed["alternatives"]

        # 2. Parallel search for all queries
        search_tasks = [self.search(q, document_ids=document_ids, top_k=top_k) for q in all_queries]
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
                    metadata={"rerank_score": r.rerank_score, "original_score": r.original_score},
                )
                for r in reranked
            ]

        return merged_result


# Default instance
hybrid_retriever = HybridRetriever()
