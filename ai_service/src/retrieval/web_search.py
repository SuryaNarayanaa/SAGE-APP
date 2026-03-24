"""
Web search retrieval using Tavily API.
Augments knowledge base with real-time web information.
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

try:
    from tavily import TavilyClient

    _tavily_available = True
except ImportError:
    TavilyClient = None  # type: ignore
    _tavily_available = False

from ..config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class WebSearchResult:
    """Result from web search."""

    title: str
    url: str
    content: str
    score: float = 0.0
    published_date: Optional[str] = None


@dataclass
class WebSearchResponse:
    """Response from web search."""

    query: str
    results: list[WebSearchResult] = field(default_factory=list)
    answer: Optional[str] = None  # Tavily's AI-generated answer


class WebSearchRetriever:
    """
    Retrieves relevant web content using Tavily search API.
    Provides real-time web augmentation for RAG.
    """

    def __init__(self, api_key: str = None, max_results: int = 5, search_depth: str = "basic"):
        """
        Initialize web search retriever.

        Args:
            api_key: Tavily API key
            max_results: Maximum results per search
            search_depth: Search depth ('basic' or 'advanced')
        """
        self.api_key = api_key or settings.tavily_api_key
        self.max_results = max_results
        self.search_depth = search_depth
        self._client = None

    @property
    def client(self) -> TavilyClient:
        """Get Tavily client."""
        if self._client is None:
            if not self.api_key or not _tavily_available:
                raise ValueError("Tavily API key not configured")
            self._client = TavilyClient(api_key=self.api_key)
        return self._client

    @property
    def is_configured(self) -> bool:
        """Check if web search is configured."""
        return bool(self.api_key) and _tavily_available

    async def search(
        self,
        query: str,
        max_results: int = None,
        include_answer: bool = True,
        include_domains: Optional[list[str]] = None,
        exclude_domains: Optional[list[str]] = None,
    ) -> WebSearchResponse:
        """
        Search the web for relevant content.

        Args:
            query: Search query
            max_results: Override default max results
            include_answer: Include AI-generated answer
            include_domains: Only search these domains
            exclude_domains: Exclude these domains

        Returns:
            WebSearchResponse with results
        """
        if not self.is_configured:
            logger.warning("Web search not configured - skipping")
            return WebSearchResponse(query=query)

        try:
            search_kwargs = {
                "query": query,
                "max_results": max_results or self.max_results,
                "search_depth": self.search_depth,
                "include_answer": include_answer,
            }

            if include_domains:
                search_kwargs["include_domains"] = include_domains
            if exclude_domains:
                search_kwargs["exclude_domains"] = exclude_domains

            response = self.client.search(**search_kwargs)

            results = []
            for result in response.get("results", []):
                results.append(
                    WebSearchResult(
                        title=result.get("title", ""),
                        url=result.get("url", ""),
                        content=result.get("content", ""),
                        score=result.get("score", 0.0),
                        published_date=result.get("published_date"),
                    )
                )

            logger.info(f"Web search returned {len(results)} results for: {query[:50]}...")

            return WebSearchResponse(query=query, results=results, answer=response.get("answer"))

        except Exception as e:
            logger.error(f"Web search failed: {e}")
            return WebSearchResponse(query=query)

    async def search_news(
        self, query: str, days: int = 7, max_results: int = None
    ) -> WebSearchResponse:
        """
        Search for recent news articles.

        Args:
            query: Search query
            days: Search within last N days
            max_results: Maximum results

        Returns:
            WebSearchResponse with news results
        """
        if not self.is_configured:
            return WebSearchResponse(query=query)

        try:
            response = self.client.search(
                query=query,
                max_results=max_results or self.max_results,
                search_depth="advanced",
                topic="news",
                days=days,
            )

            results = []
            for result in response.get("results", []):
                results.append(
                    WebSearchResult(
                        title=result.get("title", ""),
                        url=result.get("url", ""),
                        content=result.get("content", ""),
                        score=result.get("score", 0.0),
                        published_date=result.get("published_date"),
                    )
                )

            return WebSearchResponse(query=query, results=results)

        except Exception as e:
            logger.error(f"News search failed: {e}")
            return WebSearchResponse(query=query)

    async def get_url_content(self, url: str) -> Optional[str]:
        """
        Extract content from a specific URL.

        Args:
            url: URL to extract content from

        Returns:
            Extracted content or None
        """
        if not self.is_configured:
            return None

        try:
            response = self.client.extract(urls=[url])
            results = response.get("results", [])

            if results:
                return results[0].get("raw_content", "")
            return None

        except Exception as e:
            logger.error(f"URL extraction failed: {e}")
            return None


# Default instance
web_retriever = WebSearchRetriever()
