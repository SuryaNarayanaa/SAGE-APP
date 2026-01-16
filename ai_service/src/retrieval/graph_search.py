"""
Graph-based search retrieval using Neo4j graph traversal.
Leverages entity relationships for contextual retrieval.
"""

from typing import Optional, Any
from dataclasses import dataclass, field
import logging

from ..knowledge_graph.neo4j_client import Neo4jClient, neo4j_client
from ..knowledge_graph.models import ContentChunk, Entity, GraphQueryResult
from ..config.settings import settings


logger = logging.getLogger(__name__)


@dataclass
class GraphSearchResult:
    """Result from graph search."""

    chunks: list[ContentChunk] = field(default_factory=list)
    entities: list[Entity] = field(default_factory=list)
    paths: list[dict] = field(default_factory=list)
    query_context: str = ""


class GraphSearchRetriever:
    """
    Retrieves relevant content using graph traversal.
    Leverages entity relationships for contextual search.
    """

    def __init__(
        self,
        neo4j: Optional[Neo4jClient] = None,
        max_depth: Optional[int] = None,
        max_results: int = 50,
    ):
        """
        Initialize graph search retriever.

        Args:
            neo4j: Neo4j client instance
            max_depth: Maximum traversal depth
            max_results: Maximum results to return
        """
        self.neo4j = neo4j or neo4j_client
        self.max_depth = max_depth or settings.graph_search_depth
        self.max_results = max_results

    async def search_by_entity(
        self, entity_name: str, include_related: bool = True, max_depth: int = None
    ) -> GraphSearchResult:
        """
        Search for content related to a specific entity.

        Args:
            entity_name: Entity name to search for
            include_related: Include related entities
            max_depth: Override default traversal depth

        Returns:
            GraphSearchResult with chunks and entities
        """
        depth = max_depth or self.max_depth

        # First find the entity using name match or fulltext search
        query = """
        MATCH (e:Entity)
        WHERE toLower(e.name) CONTAINS toLower($name)
        OR any(alias IN e.aliases WHERE toLower(alias) CONTAINS toLower($name))
        RETURN e
        LIMIT 5
        """
        async with self.neo4j.session() as session:
            result = await session.run(query, name=entity_name)
            entities = []
            async for record in result:
                entities.append(Entity(**self.neo4j._convert_node(dict(record["e"]))))

        if not entities:
            logger.info(f"No entities found for: {entity_name}")
            return GraphSearchResult(query_context=f"No entities found for: {entity_name}")

        # Get chunks mentioning these entities
        chunks = []
        related_entities = []

        for entity in entities:
            # Get chunks that mention this entity
            chunk_query = """
            MATCH (c:ContentChunk)-[:MENTIONS]->(e:Entity {id: $entity_id})
            RETURN c
            LIMIT 20
            """
            async with self.neo4j.session() as session:
                chunk_result = await session.run(chunk_query, entity_id=entity.id)
                async for record in chunk_result:
                    chunks.append(ContentChunk(**self.neo4j._convert_node(dict(record["c"]))))

            # Get related entities if requested
            if include_related:
                related = await self.neo4j.get_related_entities(
                    entity.id, max_depth=depth, limit=self.max_results
                )
                related_entities.extend(related.nodes)

        # Deduplicate
        unique_chunks = {c.id: c for c in chunks}
        unique_entities = {e.id: e for e in entities + related_entities}

        return GraphSearchResult(
            chunks=list(unique_chunks.values()),
            entities=list(unique_entities.values()),
            query_context=f"Entity search for: {entity_name}",
        )

    async def search_by_relationship(
        self, subject: str, relation: str, object_name: Optional[str] = None
    ) -> GraphSearchResult:
        """
        Search for content matching a relationship pattern.

        Args:
            subject: Subject entity name
            relation: Relationship type
            object_name: Optional object entity name

        Returns:
            GraphSearchResult with matching content
        """
        if object_name:
            query = """
            MATCH (s:Entity)-[r]->(o:Entity)
            WHERE toLower(s.name) CONTAINS toLower($subject)
            AND toLower(type(r)) CONTAINS toUpper($relation)
            AND toLower(o.name) CONTAINS toLower($object)
            WITH s, r, o
            OPTIONAL MATCH (c:ContentChunk)-[:MENTIONS]->(s)
            OPTIONAL MATCH (c2:ContentChunk)-[:MENTIONS]->(o)
            RETURN s, type(r) as rel_type, o, collect(DISTINCT c) + collect(DISTINCT c2) as chunks
            LIMIT 10
            """
            params = {"subject": subject, "relation": relation, "object": object_name}
        else:
            query = """
            MATCH (s:Entity)-[r]->(o:Entity)
            WHERE toLower(s.name) CONTAINS toLower($subject)
            AND toLower(type(r)) CONTAINS toUpper($relation)
            WITH s, r, o
            OPTIONAL MATCH (c:ContentChunk)-[:MENTIONS]->(s)
            OPTIONAL MATCH (c2:ContentChunk)-[:MENTIONS]->(o)
            RETURN s, type(r) as rel_type, o, collect(DISTINCT c) + collect(DISTINCT c2) as chunks
            LIMIT 10
            """
            params = {"subject": subject, "relation": relation}

        entities = []
        chunks = []
        paths = []

        async with self.neo4j.session() as session:
            result = await session.run(query, **params)
            async for record in result:
                entities.append(Entity(**self.neo4j._convert_node(dict(record["s"]))))
                entities.append(Entity(**self.neo4j._convert_node(dict(record["o"]))))

                for chunk_data in record["chunks"]:
                    if chunk_data:
                        chunks.append(ContentChunk(**self.neo4j._convert_node(dict(chunk_data))))

                paths.append(
                    {
                        "subject": record["s"]["name"],
                        "relation": record["rel_type"],
                        "object": record["o"]["name"],
                    }
                )

        # Deduplicate
        unique_chunks = {c.id: c for c in chunks}
        unique_entities = {e.id: e for e in entities}

        return GraphSearchResult(
            chunks=list(unique_chunks.values()),
            entities=list(unique_entities.values()),
            paths=paths,
            query_context=f"Relationship search: {subject} -{relation}-> {object_name or '*'}",
        )

    async def expand_context(
        self,
        chunk_ids: list[str],
        include_adjacent: bool = True,
        include_entities: bool = True,
    ) -> list[dict]:
        """
        Expand context around given chunks.

        Args:
            chunk_ids: List of chunk IDs
            include_adjacent: Include adjacent chunks
            include_entities: Include mentioned entities

        Returns:
            List of context dictionaries
        """
        contexts = []

        for chunk_id in chunk_ids:
            context = await self.neo4j.get_chunk_context(
                chunk_id,
                include_adjacent=include_adjacent,
                include_entities=include_entities,
            )
            contexts.append(context)

        return contexts

    async def get_document_graph(self, document_id: str) -> GraphQueryResult:
        """
        Get the complete graph for a document.

        Args:
            document_id: Document ID

        Returns:
            GraphQueryResult with all nodes and relationships
        """
        query = """
        MATCH (d:SourceDocument {id: $document_id})-[:HAS_CHUNK]->(c:ContentChunk)
        OPTIONAL MATCH (c)-[:MENTIONS]->(e:Entity)
        RETURN d, collect(DISTINCT c) as chunks, collect(DISTINCT e) as entities
        """
        async with self.neo4j.session() as session:
            result = await session.run(query, document_id=document_id)
            record = await result.single()

            if not record:
                return GraphQueryResult()

            chunks = [ContentChunk(**self.neo4j._convert_node(dict(c))) for c in record["chunks"]]
            entities = [
                Entity(**self.neo4j._convert_node(dict(e))) for e in record["entities"] if e
            ]

            return GraphQueryResult(chunks=chunks, nodes=entities)


# Default instance
graph_retriever = GraphSearchRetriever()
