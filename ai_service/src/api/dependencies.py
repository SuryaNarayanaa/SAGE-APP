from typing import Optional

from ..ingestion.orchestrator import IngestionOrchestrator
from ..knowledge_graph.graph_builder import GraphBuilder
from ..knowledge_graph.neo4j_client import Neo4jClient
from ..processing.embeddings import EmbeddingGenerator
from ..services.convex_client import ConvexClient

# Global instances managed by lifespan
_convex_client: Optional[ConvexClient] = None
_neo4j_client: Optional[Neo4jClient] = None
_orchestrator: Optional[IngestionOrchestrator] = None
_graph_builder: Optional[GraphBuilder] = None
_embedding_generator: Optional[EmbeddingGenerator] = None


def init_dependencies(
    convex: ConvexClient,
    neo4j: Neo4jClient,
    orch: IngestionOrchestrator,
    graph: Optional[GraphBuilder] = None,
    embedder: Optional[EmbeddingGenerator] = None,
) -> None:
    """
    Initialize global dependencies.

    Args:
        convex: Convex client instance
        neo4j: Neo4j client instance
        orch: Ingestion orchestrator instance
        graph: Graph builder instance (optional, created if not provided)
        embedder: Embedding generator instance (optional, uses default if not provided)
    """
    global _convex_client, _neo4j_client, _orchestrator, _graph_builder, _embedding_generator
    _convex_client = convex
    _neo4j_client = neo4j
    _orchestrator = orch
    _graph_builder = graph
    _embedding_generator = embedder


def get_convex_client() -> ConvexClient:
    """
    Dependency to get the Convex client.

    Returns:
        ConvexClient instance

    Raises:
        RuntimeError: If client is not initialized
    """
    if _convex_client is None:
        raise RuntimeError("ConvexClient is not initialized")
    return _convex_client


def get_neo4j_client() -> Neo4jClient:
    """
    Dependency to get the Neo4j client.

    Returns:
        Neo4jClient instance

    Raises:
        RuntimeError: If client is not initialized
    """
    if _neo4j_client is None:
        raise RuntimeError("Neo4jClient is not initialized")
    return _neo4j_client


def get_orchestrator() -> IngestionOrchestrator:
    """
    Dependency to get the Ingestion Orchestrator.

    Returns:
        IngestionOrchestrator instance

    Raises:
        RuntimeError: If orchestrator is not initialized
    """
    if _orchestrator is None:
        raise RuntimeError("IngestionOrchestrator is not initialized")
    return _orchestrator


def get_graph_builder() -> GraphBuilder:
    """
    Dependency to get the Graph Builder.

    Returns a new GraphBuilder instance if not explicitly initialized,
    using the initialized Neo4j client.

    Returns:
        GraphBuilder instance

    Raises:
        RuntimeError: If Neo4j client is not initialized
    """
    if _graph_builder is not None:
        return _graph_builder
    # Create with neo4j client if available
    if _neo4j_client is not None:
        from ..knowledge_graph.graph_builder import GraphBuilder

        return GraphBuilder(neo4j=_neo4j_client)
    raise RuntimeError("Neo4jClient is not initialized for GraphBuilder")


def get_embedding_generator() -> EmbeddingGenerator:
    """
    Dependency to get the Embedding Generator.

    Returns the initialized embedding generator or the default singleton.

    Returns:
        EmbeddingGenerator instance
    """
    if _embedding_generator is not None:
        return _embedding_generator
    # Fallback to module-level singleton
    from ..processing.embeddings import embedding_generator

    return embedding_generator
