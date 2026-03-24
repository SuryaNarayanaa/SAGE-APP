"""
Vector search retrieval using Neo4j vector index.
Performs semantic similarity search on chunk embeddings.
"""

import logging
from dataclasses import dataclass
from typing import Optional

from ..config.settings import settings
from ..knowledge_graph.models import ContentChunk
from ..knowledge_graph.neo4j_client import Neo4jClient, neo4j_client
from ..processing.embeddings import EmbeddingGenerator, embedding_generator

logger = logging.getLogger(__name__)


@dataclass
class VectorSearchResult:
    """Result from vector search."""

    chunk: ContentChunk
    score: float
    document_id: str

    @property
    def is_high_confidence(self) -> bool:
        return self.score >= 0.8


class VectorSearchRetriever:
    """
    Retrieves relevant chunks using vector similarity search.
    Uses Neo4j vector index for efficient search.
    """

    def __init__(
        self,
        neo4j: Neo4jClient = None,
        embedder: EmbeddingGenerator = None,
        top_k: int = None,
        min_score: float = 0.5,
    ):
        """
        Initialize vector search retriever.

        Args:
            neo4j: Neo4j client instance
            embedder: Embedding generator instance
            top_k: Number of results to return
            min_score: Minimum similarity score
        """
        self.neo4j = neo4j or neo4j_client
        self.embedder = embedder or embedding_generator
        self.top_k = top_k or settings.vector_search_top_k
        self.min_score = min_score

    async def search(
        self,
        query: str,
        top_k: int = None,
        min_score: float = None,
        document_ids: Optional[list[str]] = None,
    ) -> list[VectorSearchResult]:
        """
        Search for relevant chunks by semantic similarity.

        Args:
            query: Search query text
            top_k: Number of results (overrides default)
            min_score: Minimum score (overrides default)
            document_ids: Optional filter by document IDs

        Returns:
            List of VectorSearchResult objects
        """
        top_k = top_k or self.top_k
        min_score = min_score or self.min_score

        # Generate query embedding
        await self.embedder.ensure_backend_selected()
        query_embedding = await self.embedder.embed_text(query)

        # Perform vector search
        results = await self.neo4j.vector_search(
            query_embedding=query_embedding,
            top_k=top_k * 2 if document_ids else top_k,  # Get more if filtering
            min_score=min_score,
            embedding_provider=self.embedder.provider_name,
            embedding_version=self.embedder.embedding_version,
        )

        # Convert to result objects
        search_results = []
        for chunk, score in results:
            # Filter by document if specified
            if document_ids and chunk.document_id not in document_ids:
                continue

            search_results.append(
                VectorSearchResult(chunk=chunk, score=score, document_id=chunk.document_id)
            )

            if len(search_results) >= top_k:
                break

        logger.info(f"Vector search returned {len(search_results)} results for: {query[:50]}...")
        return search_results

    async def search_similar_chunks(
        self, chunk_id: str, top_k: int = 5, exclude_same_document: bool = False
    ) -> list[VectorSearchResult]:
        """
        Find chunks similar to a given chunk.

        Args:
            chunk_id: Reference chunk ID
            top_k: Number of results
            exclude_same_document: Exclude chunks from same document

        Returns:
            List of similar chunks
        """
        # Get the reference chunk
        context = await self.neo4j.get_chunk_context(chunk_id)
        if not context["chunk"]:
            return []

        chunk = context["chunk"]

        # Search using chunk's embedding
        results = await self.neo4j.vector_search(
            query_embedding=chunk.embedding,
            top_k=top_k + 1,  # +1 to exclude self
            min_score=0.5,
        )

        search_results = []
        for result_chunk, score in results:
            # Skip self
            if result_chunk.id == chunk_id:
                continue

            # Optionally exclude same document
            if exclude_same_document and result_chunk.document_id == chunk.document_id:
                continue

            search_results.append(
                VectorSearchResult(
                    chunk=result_chunk,
                    score=score,
                    document_id=result_chunk.document_id,
                )
            )

            if len(search_results) >= top_k:
                break

        return search_results


# Default instance
vector_retriever = VectorSearchRetriever()
