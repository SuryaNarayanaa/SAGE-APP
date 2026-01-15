"""
Query enhancement module with expansion, rewriting, and reranking.
Improves retrieval quality through query processing.
"""

import asyncio
from typing import Optional
from dataclasses import dataclass
import logging
import re
import json

from ..generation.llm_client import LLMClient, llm_client
from ..processing.embeddings import EmbeddingGenerator, embedding_generator


logger = logging.getLogger(__name__)


# Query expansion prompt
QUERY_EXPANSION_PROMPT = """You are a search query expansion expert. Given a user query, generate 3-5 alternative search queries that would help find relevant information.

Consider:
- Synonyms and related terms
- Different phrasings of the same concept
- More specific and more general versions
- Related concepts that might appear in relevant documents

Original query: {query}

Return ONLY a JSON array of alternative queries, nothing else:
["query1", "query2", "query3"]"""


# Query intent classification prompt
QUERY_INTENT_PROMPT = """Analyze this query and classify its intent.

Query: {query}

Return a JSON object with:
{{
  "intent": "factual|comparative|procedural|exploratory|definitional",
  "entities": ["list", "of", "entities"],
  "keywords": ["important", "keywords"],
  "is_question": true/false,
  "complexity": "simple|moderate|complex"
}}"""


@dataclass
class ExpandedQuery:
    """Expanded query with alternatives."""

    original: str
    alternatives: list[str]
    keywords: list[str]
    entities: list[str]

    @property
    def all_queries(self) -> list[str]:
        """Get all queries including original."""
        return [self.original] + self.alternatives


@dataclass
class QueryIntent:
    """Analyzed query intent."""

    intent: str
    entities: list[str]
    keywords: list[str]
    is_question: bool
    complexity: str


@dataclass
class RankedResult:
    """A search result with relevance score."""

    content: str
    original_score: float
    rerank_score: float
    final_score: float
    metadata: dict


class QueryExpander:
    """
    Expands queries to improve retrieval recall.
    Uses LLM for semantic expansion.
    """

    def __init__(self, llm: LLMClient = None):
        """
        Initialize query expander.

        Args:
            llm: LLM client for expansion
        """
        self.llm = llm or llm_client

    async def expand(self, query: str, max_alternatives: int = 3) -> ExpandedQuery:
        """
        Expand a query into alternatives.

        Args:
            query: Original query
            max_alternatives: Maximum number of alternatives

        Returns:
            ExpandedQuery with alternatives
        """
        try:
            prompt = QUERY_EXPANSION_PROMPT.format(query=query)
            response = await self.llm.generate(prompt, temperature=0.3)

            # Parse JSON response
            alternatives = self._parse_alternatives(response.content)
            alternatives = alternatives[:max_alternatives]

            # Extract keywords and entities
            keywords = self._extract_keywords(query)
            entities = await self._extract_entities(query)

            return ExpandedQuery(
                original=query, alternatives=alternatives, keywords=keywords, entities=entities
            )

        except Exception as e:
            logger.warning(f"Query expansion failed: {e}")
            return ExpandedQuery(
                original=query, alternatives=[], keywords=self._extract_keywords(query), entities=[]
            )

    def _parse_alternatives(self, response: str) -> list[str]:
        """Parse alternatives from LLM response."""
        try:
            # Find JSON array in response
            match = re.search(r"\[.*?\]", response, re.DOTALL)
            if match:
                return json.loads(match.group())
        except json.JSONDecodeError:
            pass
        return []

    def _extract_keywords(self, query: str) -> list[str]:
        """Extract important keywords from query."""
        # Remove common stop words
        stop_words = {
            "a",
            "an",
            "the",
            "is",
            "are",
            "was",
            "were",
            "be",
            "been",
            "being",
            "have",
            "has",
            "had",
            "do",
            "does",
            "did",
            "will",
            "would",
            "could",
            "should",
            "may",
            "might",
            "can",
            "what",
            "which",
            "who",
            "whom",
            "whose",
            "where",
            "when",
            "why",
            "how",
            "this",
            "that",
            "these",
            "those",
            "i",
            "you",
            "he",
            "she",
            "it",
            "we",
            "they",
            "me",
            "him",
            "her",
            "us",
            "them",
            "my",
            "your",
            "his",
            "its",
            "our",
            "their",
            "and",
            "or",
            "but",
            "if",
            "then",
            "else",
            "for",
            "of",
            "to",
            "from",
            "with",
            "by",
            "about",
            "as",
            "into",
            "through",
            "during",
            "before",
            "after",
            "above",
            "below",
        }

        words = re.findall(r"\b\w+\b", query.lower())
        keywords = [w for w in words if w not in stop_words and len(w) > 2]
        return keywords

    async def _extract_entities(self, query: str) -> list[str]:
        """Extract named entities from query."""
        # Simple capitalized word extraction
        # Could use spaCy for better NER
        entities = re.findall(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b", query)
        return list(set(entities))


class QueryAnalyzer:
    """
    Analyzes query intent and characteristics.
    Helps optimize retrieval strategy.
    """

    def __init__(self, llm: LLMClient = None):
        """
        Initialize query analyzer.

        Args:
            llm: LLM client for analysis
        """
        self.llm = llm or llm_client

    async def analyze(self, query: str) -> QueryIntent:
        """
        Analyze query intent and extract features.

        Args:
            query: Query to analyze

        Returns:
            QueryIntent with analysis results
        """
        try:
            prompt = QUERY_INTENT_PROMPT.format(query=query)
            response = await self.llm.generate(prompt, temperature=0.1)

            # Parse JSON response
            match = re.search(r"\{.*?\}", response.content, re.DOTALL)
            if match:
                data = json.loads(match.group())
                return QueryIntent(
                    intent=data.get("intent", "exploratory"),
                    entities=data.get("entities", []),
                    keywords=data.get("keywords", []),
                    is_question=data.get("is_question", True),
                    complexity=data.get("complexity", "moderate"),
                )
        except Exception as e:
            logger.warning(f"Query analysis failed: {e}")

        # Fallback analysis
        return QueryIntent(
            intent="exploratory",
            entities=[],
            keywords=[],
            is_question=query.strip().endswith("?"),
            complexity="moderate",
        )

    def classify_simple(self, query: str) -> dict:
        """
        Simple rule-based query classification.
        Faster than LLM-based analysis.
        """
        query_lower = query.lower().strip()

        # Question type detection
        question_words = {
            "what": "definitional",
            "who": "factual",
            "where": "factual",
            "when": "factual",
            "why": "explanatory",
            "how": "procedural",
            "which": "comparative",
            "compare": "comparative",
            "difference": "comparative",
            "vs": "comparative",
            "versus": "comparative",
        }

        intent = "exploratory"
        for word, word_intent in question_words.items():
            if query_lower.startswith(word) or f" {word} " in query_lower:
                intent = word_intent
                break

        # Complexity estimation
        word_count = len(query.split())
        if word_count <= 5:
            complexity = "simple"
        elif word_count <= 15:
            complexity = "moderate"
        else:
            complexity = "complex"

        return {
            "intent": intent,
            "is_question": query_lower.endswith("?"),
            "complexity": complexity,
            "word_count": word_count,
        }


class CrossEncoderReranker:
    """
    Reranks search results using cross-encoder scoring.
    Provides more accurate relevance scoring than bi-encoder.
    """

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        """
        Initialize reranker.

        Args:
            model_name: HuggingFace cross-encoder model
        """
        self.model_name = model_name
        self._model = None

    @property
    def model(self):
        """Lazy-load cross-encoder model."""
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder

                logger.info(f"Loading cross-encoder: {self.model_name}")
                self._model = CrossEncoder(self.model_name)
            except ImportError:
                logger.warning("CrossEncoder not available, using score-based reranking")
                self._model = None
        return self._model

    async def rerank(
        self, query: str, results: list[dict], top_k: int = 10, score_threshold: float = 0.0
    ) -> list[RankedResult]:
        """
        Rerank search results by relevance to query.

        Args:
            query: Search query
            results: List of search results with 'content' and 'score'
            top_k: Number of results to return
            score_threshold: Minimum score to include

        Returns:
            Reranked results
        """
        if not results:
            return []

        if self.model is None:
            # Fallback: score-based ranking
            return self._score_based_rerank(results, top_k)

        # Create query-document pairs
        pairs = [(query, r.get("content", "")) for r in results]

        # Get cross-encoder scores
        scores = await asyncio.to_thread(self.model.predict, pairs)

        # Combine with original scores
        ranked_results = []
        for i, (result, rerank_score) in enumerate(zip(results, scores)):
            original_score = result.get("score", 0.5)
            # Weighted combination
            final_score = 0.4 * original_score + 0.6 * float(rerank_score)

            if final_score >= score_threshold:
                ranked_results.append(
                    RankedResult(
                        content=result.get("content", ""),
                        original_score=original_score,
                        rerank_score=float(rerank_score),
                        final_score=final_score,
                        metadata=result.get("metadata", {}),
                    )
                )

        # Sort by final score
        ranked_results.sort(key=lambda x: x.final_score, reverse=True)

        return ranked_results[:top_k]

    def _score_based_rerank(self, results: list[dict], top_k: int) -> list[RankedResult]:
        """Fallback reranking based on original scores."""
        ranked = sorted(results, key=lambda x: x.get("score", 0), reverse=True)

        return [
            RankedResult(
                content=r.get("content", ""),
                original_score=r.get("score", 0.5),
                rerank_score=r.get("score", 0.5),
                final_score=r.get("score", 0.5),
                metadata=r.get("metadata", {}),
            )
            for r in ranked[:top_k]
        ]


class QueryProcessor:
    """
    Complete query processing pipeline.
    Combines expansion, analysis, and result reranking.
    """

    def __init__(
        self, llm: LLMClient = None, enable_expansion: bool = True, enable_reranking: bool = True
    ):
        """
        Initialize query processor.

        Args:
            llm: LLM client
            enable_expansion: Enable query expansion
            enable_reranking: Enable result reranking
        """
        self.expander = QueryExpander(llm)
        self.analyzer = QueryAnalyzer(llm)
        self.reranker = CrossEncoderReranker()

        self.enable_expansion = enable_expansion
        self.enable_reranking = enable_reranking

    async def process_query(self, query: str, expand: bool = None) -> dict:
        """
        Process a query for retrieval.

        Args:
            query: User query
            expand: Override expansion setting

        Returns:
            Processed query information
        """
        should_expand = expand if expand is not None else self.enable_expansion

        # Quick classification
        classification = self.analyzer.classify_simple(query)

        result = {
            "original": query,
            "classification": classification,
            "alternatives": [],
            "keywords": [],
            "entities": [],
        }

        # Expand if enabled
        if should_expand:
            expanded = await self.expander.expand(query)
            result["alternatives"] = expanded.alternatives
            result["keywords"] = expanded.keywords
            result["entities"] = expanded.entities

        return result

    async def rerank_results(
        self, query: str, results: list[dict], top_k: int = 10
    ) -> list[RankedResult]:
        """
        Rerank search results.

        Args:
            query: Search query
            results: Search results
            top_k: Number to return

        Returns:
            Reranked results
        """
        if not self.enable_reranking:
            return self.reranker._score_based_rerank(results, top_k)

        return await self.reranker.rerank(query, results, top_k)


# Default instances
query_expander = QueryExpander()
query_analyzer = QueryAnalyzer()
query_processor = QueryProcessor()
