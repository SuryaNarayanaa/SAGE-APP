"""
SAGE Retrieval Module.
Vector search, graph traversal, web search, and hybrid retrieval.
"""

from .vector_search import (
    VectorSearchResult,
    VectorSearchRetriever,
    vector_retriever,
)
from .graph_search import (
    GraphSearchResult,
    GraphSearchRetriever,
    graph_retriever,
)
from .web_search import (
    WebSearchResponse,
    WebSearchRetriever,
    web_retriever,
)
from .hybrid_retriever import (
    RetrievalSource,
    RetrievedContext,
    HybridSearchResult,
    HybridRetriever,
    hybrid_retriever,
)
from .query_enhancement import (
    ExpandedQuery,
    QueryIntent,
    QueryExpander,
    QueryAnalyzer,
    QueryProcessor,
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
