"""
SAGE Retrieval Module.
Vector search, graph traversal, web search, and hybrid retrieval.
"""

from .graph_search import (
    GraphSearchResult,
    GraphSearchRetriever,
    graph_retriever,
)
from .hybrid_retriever import (
    HybridRetriever,
    HybridSearchResult,
    RetrievalSource,
    RetrievedContext,
    hybrid_retriever,
)
from .query_enhancement import (
    ExpandedQuery,
    QueryAnalyzer,
    QueryExpander,
    QueryIntent,
    QueryProcessor,
)
from .vector_search import (
    VectorSearchResult,
    VectorSearchRetriever,
    vector_retriever,
)
from .web_search import (
    WebSearchResponse,
    WebSearchRetriever,
    web_retriever,
)

__all__ = [
    # Vector Search
    "VectorSearchResult",
    "VectorSearchRetriever",
    "vector_retriever",
    # Graph Search
    "GraphSearchResult",
    "GraphSearchRetriever",
    "graph_retriever",
    # Web Search
    "WebSearchResponse",
    "WebSearchRetriever",
    "web_retriever",
    # Hybrid Retrieval
    "RetrievalSource",
    "RetrievedContext",
    "HybridSearchResult",
    "HybridRetriever",
    "hybrid_retriever",
    # Query Enhancement
    "ExpandedQuery",
    "QueryIntent",
    "QueryExpander",
    "QueryAnalyzer",
    "QueryProcessor",
]
