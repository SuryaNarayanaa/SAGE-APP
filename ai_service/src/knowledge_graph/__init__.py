"""
SAGE Knowledge Graph Module.
Neo4j integration, entity extraction, and graph building.
"""

from .entity_extractor import (
    EntityExtractor,
    entity_extractor,
)
from .graph_builder import (
    GraphBuilder,
    graph_builder,
)
from .models import (
    ContentChunk,
    Entity,
    EntityType,
    GraphQueryResult,
    Relationship,
    RelationType,
    SourceDocument,
    Triple,
)
from .neo4j_client import (
    Neo4jClient,
    neo4j_client,
)
from .relationship_extractor import (
    RelationshipExtractor,
    relationship_extractor,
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
    # Relationship Extraction
    "RelationshipExtractor",
    "relationship_extractor",
]
