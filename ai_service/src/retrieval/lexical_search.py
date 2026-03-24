"""
Lexical search retrieval using Neo4j fulltext index.
Performs exact-term retrieval on chunk content.
"""

import logging
from dataclasses import dataclass
from typing import Optional

from ..config.settings import settings
from ..knowledge_graph.models import ContentChunk
from ..knowledge_graph.neo4j_client import Neo4jClient, neo4j_client

logger = logging.getLogger(__name__)


@dataclass
class LexicalSearchResult:
    """Result from lexical search."""

    chunk: ContentChunk
    score: float
    document_id: str


class LexicalSearchRetriever:
    """
    Retrieves relevant chunks using fulltext lexical search.

    This complements dense retrieval for exact phrases, identifiers, and
    domain-specific terminology that semantic encoders often miss.
    """

    def __init__(
        self,
        neo4j: Neo4jClient = None,
        top_k: int = None,
    ):
        """
        Initialize lexical search retriever.

        Args:
            neo4j: Neo4j client instance.
            top_k: Number of results to return.
        """
        self.neo4j = neo4j or neo4j_client
        self.top_k = top_k or settings.vector_search_top_k

    async def search(
        self,
        query: str,
        top_k: int = None,
        document_ids: Optional[list[str]] = None,
    ) -> list[LexicalSearchResult]:
        """
        Search for relevant chunks by lexical match.

        Args:
            query: Search query text.
            top_k: Number of results.
            document_ids: Optional filter by document IDs.

        Returns:
            List of lexical search results.
        """
        top_k = top_k or self.top_k
        raw_results = await self.neo4j.fulltext_search(
            query_text=query,
            limit=top_k * 2 if document_ids else top_k,
        )

        search_results: list[LexicalSearchResult] = []
        for chunk, score in raw_results:
            if document_ids and chunk.document_id not in document_ids:
                continue

            search_results.append(
                LexicalSearchResult(
                    chunk=chunk,
                    score=float(score),
                    document_id=chunk.document_id,
                )
            )

            if len(search_results) >= top_k:
                break

        logger.info("Lexical search returned %s results for: %s...", len(search_results), query[:50])
        return search_results


lexical_retriever = LexicalSearchRetriever()
