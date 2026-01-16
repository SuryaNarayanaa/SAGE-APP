"""
SAGE Knowledge Graph Module.
Neo4j integration, entity extraction, and graph building.
"""

from .models import (
    Entity,
    Relationship,
    ContentChunk,
    SourceDocument,
    Triple,
    GraphQueryResult,
    EntityType,
    RelationType,
)
from .neo4j_client import (
    Neo4jClient,
    neo4j_client,
)
from .entity_extractor import (
    EntityExtractor,
    entity_extractor,
)
from .graph_builder import (
    GraphBuilder,
    graph_builder,
)

__all__ = [
    # Models
    "Entity",
    "Relationship",
    "ContentChunk",
    "SourceDocument",
    "Triple",
    "GraphQueryResult",
    "EntityType",
    "RelationType",
    # Neo4j
    "Neo4jClient",
    "neo4j_client",
    # Entity Extraction
    "EntityExtractor",
    "entity_extractor",
    # Graph Building
    "GraphBuilder",
    "graph_builder",
]
