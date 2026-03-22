"""
Neo4j client for knowledge graph operations.
Handles connection, CRUD operations, and vector search.
"""

import logging
from contextlib import asynccontextmanager
from typing import Any, Optional

from neo4j import AsyncDriver, AsyncGraphDatabase
from neo4j.exceptions import AuthError, ServiceUnavailable

from ..config.settings import settings
from .models import (
    ContentChunk,
    Entity,
    GraphQueryResult,
    Relationship,
    SourceDocument,
)

logger = logging.getLogger(__name__)


class Neo4jClient:
    """
    Async Neo4j client for knowledge graph operations.
    Manages connections and provides CRUD operations.
    """

    def __init__(
        self,
        uri: str = None,
        user: str = None,
        password: str = None,
        database: str = None,
    ):
        """
        Initialize Neo4j client.

        Args:
            uri: Neo4j connection URI
            user: Neo4j username
            password: Neo4j password
            database: Database name
        """
        self.uri = uri or settings.neo4j_uri
        self.user = user or settings.neo4j_user
        self.password = password or settings.neo4j_password
        self.database = database or settings.neo4j_database
        self._driver: Optional[AsyncDriver] = None

    def _convert_node(self, node: dict) -> dict:
        """Convert Neo4j types to standard Python types."""
        converted = {}
        for k, v in node.items():
            # Handle Neo4j DateTime (has isoformat method)
            if hasattr(v, "isoformat"):
                converted[k] = v.isoformat()
            else:
                converted[k] = v
        return converted

    async def connect(self) -> None:
        """Establish connection to Neo4j."""
        try:
            self._driver = AsyncGraphDatabase.driver(self.uri, auth=(self.user, self.password))
            # Verify connectivity
            await self._driver.verify_connectivity()
            logger.info(f"Connected to Neo4j at {self.uri}")
        except AuthError as e:
            logger.error(f"Neo4j authentication failed: {e}")
            raise
        except ServiceUnavailable as e:
            logger.error(f"Neo4j service unavailable: {e}")
            raise

    async def close(self) -> None:
        """Close the Neo4j connection."""
        if self._driver:
            await self._driver.close()
            self._driver = None
            logger.info("Neo4j connection closed")

    @asynccontextmanager
    async def session(self):
        """Get a Neo4j session."""
        if not self._driver:
            await self.connect()

        session = self._driver.session(database=self.database)
        try:
            yield session
        finally:
            await session.close()

    async def initialize_schema(self) -> None:
        """Create constraints and indexes in Neo4j."""
        async with self.session() as session:
            # Constraints for unique IDs
            constraints = [
                "CREATE CONSTRAINT source_document_id IF NOT EXISTS FOR (d:SourceDocument) REQUIRE d.id IS UNIQUE",
                "CREATE CONSTRAINT content_chunk_id IF NOT EXISTS FOR (c:ContentChunk) REQUIRE c.id IS UNIQUE",
                "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE",
            ]

            for constraint in constraints:
                await session.run(constraint)

            # Vector index for semantic search
            vector_index = """
            CREATE VECTOR INDEX chunk_embeddings IF NOT EXISTS
            FOR (c:ContentChunk) ON c.embedding
            OPTIONS {indexConfig: {
                `vector.dimensions`: $dimensions,
                `vector.similarity_function`: 'cosine'
            }}
            """
            await session.run(vector_index, dimensions=settings.embedding_dimensions)

            # Fulltext index for keyword search
            fulltext_index = """
            CREATE FULLTEXT INDEX chunk_content IF NOT EXISTS
            FOR (c:ContentChunk) ON EACH [c.content]
            """
            await session.run(fulltext_index)

            logger.info("Neo4j schema initialized")

    # ==================== Document Operations ====================

    async def create_document(self, document: SourceDocument) -> SourceDocument:
        """Create a source document node."""
        query = """
        CREATE (d:SourceDocument {
            id: $id,
            filename: $filename,
            file_type: $file_type,
            convex_document_id: $convex_document_id,
            convex_storage_id: $convex_storage_id,
            user_id: $user_id,
            title: $title,
            author: $author,
            description: $description,
            page_count: $page_count,
            duration: $duration,
            url: $url,
            status: $status,
            chunk_count: $chunk_count,
            entity_count: $entity_count,
            created_at: datetime()
        })
        RETURN d
        """
        async with self.session() as session:
            await session.run(query, **document.model_dump(exclude={"created_at", "processed_at"}))
        return document

    async def get_document(self, document_id: str) -> Optional[SourceDocument]:
        """Get a document by ID."""
        query = "MATCH (d:SourceDocument {id: $id}) RETURN d"
        async with self.session() as session:
            result = await session.run(query, id=document_id)
            record = await result.single()
            if record:
                # Use _convert_node to handle Neo4j DateTime before Pydantic validation
                data = self._convert_node(dict(record["d"]))
                return SourceDocument(**data)
        return None

    async def get_all_documents(
        self, user_id: Optional[str] = None, limit: int = 50
    ) -> list[SourceDocument]:
        """Get all documents ordered by creation time."""
        if user_id and user_id != "anonymous":
            # Return documents for this user PLUS any public/anonymous documents
            query = """
            MATCH (d:SourceDocument)
            WHERE d.user_id = $user_id OR d.user_id IS NULL OR d.user_id = 'anonymous'
            RETURN d ORDER BY d.created_at DESC LIMIT $limit
            """
            params = {"user_id": user_id, "limit": limit}
        else:
            query = "MATCH (d:SourceDocument) RETURN d ORDER BY d.created_at DESC LIMIT $limit"
            params = {"limit": limit}

        async with self.session() as session:
            result = await session.run(query, **params)
            documents = []
            async for record in result:
                # Use _convert_node to handle Neo4j DateTime before Pydantic validation
                data = self._convert_node(dict(record["d"]))
                documents.append(SourceDocument(**data))
            return documents

    async def update_document_status(self, document_id: str, status: str, **kwargs) -> None:
        """Update document processing status."""
        set_clauses = ["d.status = $status", "d.processed_at = datetime()"]
        params = {"id": document_id, "status": status}

        for key, value in kwargs.items():
            set_clauses.append(f"d.{key} = ${key}")
            params[key] = value

        query = f"MATCH (d:SourceDocument {{id: $id}}) SET {', '.join(set_clauses)}"
        async with self.session() as session:
            await session.run(query, **params)

    async def delete_document(self, document_id: str) -> bool:
        """
        Delete a document and all its associated chunks and entities.
        Entities that are only linked to this document will be deleted.
        Entities linked to other documents are preserved but their stale refs are cleaned.
        """
        async with self.session() as session:
            # Step 1: Delete entities that are ONLY linked to this document
            orphan_entity_query = """
            MATCH (e:Entity {source_document_id: $id})
            WHERE NOT EXISTS {
                MATCH (c:ContentChunk)-[:MENTIONS]->(e)
                WHERE c.document_id <> $id
            }
            DETACH DELETE e
            """
            await session.run(orphan_entity_query, id=document_id)

            # Step 2: Update surviving entities to clear stale source references
            update_stale_entity_refs = """
            MATCH (e:Entity)
            WHERE e.source_document_id = $id
            SET e.source_document_id = null, e.source_chunk_id = null
            """
            await session.run(update_stale_entity_refs, id=document_id)

            # Step 3: Delete chunks and document
            query = """
            MATCH (d:SourceDocument {id: $id})
            OPTIONAL MATCH (d)-[:HAS_CHUNK]->(c:ContentChunk)
            DETACH DELETE c, d
            """
            result = await session.run(query, id=document_id)
            summary = await result.consume()

            # Step 4: Clean stale relationship source_chunk_id references
            cleanup_rel_refs = """
            MATCH ()-[r]->()
            WHERE r.source_chunk_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (c:ContentChunk {id: r.source_chunk_id})
            }
            SET r.source_chunk_id = null
            """
            await session.run(cleanup_rel_refs)

            return summary.counters.nodes_deleted > 0

    async def delete_document_by_convex_id(self, convex_document_id: str) -> bool:
        """
        Delete a document by its Convex document ID.

        This is used when documents are deleted from the Convex frontend
        and we need to clean up the corresponding graph data.

        Args:
            convex_document_id: The Convex document ID (not the internal Neo4j ID)

        Returns:
            True if document was found and deleted, False otherwise
        """
        async with self.session() as session:
            # First, get the internal document ID
            get_id_query = """
            MATCH (d:SourceDocument {convex_document_id: $convex_id})
            RETURN d.id as id
            """
            result = await session.run(get_id_query, convex_id=convex_document_id)
            record = await result.single()

            if not record:
                return False

            document_id = record["id"]

            # Step 1: Delete entities that are ONLY linked to this document
            orphan_entity_query = """
            MATCH (e:Entity {source_document_id: $id})
            WHERE NOT EXISTS {
                MATCH (c:ContentChunk)-[:MENTIONS]->(e)
                WHERE c.document_id <> $id
            }
            DETACH DELETE e
            """
            await session.run(orphan_entity_query, id=document_id)

            # Step 2: Update surviving entities to clear stale source references
            update_stale_entity_refs = """
            MATCH (e:Entity)
            WHERE e.source_document_id = $id
            SET e.source_document_id = null, e.source_chunk_id = null
            """
            await session.run(update_stale_entity_refs, id=document_id)

            # Step 3: Delete chunks and document
            query = """
            MATCH (d:SourceDocument {id: $id})
            OPTIONAL MATCH (d)-[:HAS_CHUNK]->(c:ContentChunk)
            DETACH DELETE c, d
            """
            result = await session.run(query, id=document_id)
            summary = await result.consume()

            # Step 4: Clean stale relationship source_chunk_id references
            cleanup_rel_refs = """
            MATCH ()-[r]->()
            WHERE r.source_chunk_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (c:ContentChunk {id: r.source_chunk_id})
            }
            SET r.source_chunk_id = null
            """
            await session.run(cleanup_rel_refs)

            return summary.counters.nodes_deleted > 0

    async def delete_documents_batch(self, document_ids: list[str]) -> int:
        """
        Delete multiple documents and their associated chunks and entities.
        Returns the number of nodes deleted.
        """
        async with self.session() as session:
            # Step 1: Delete orphaned entities (only linked to these documents)
            orphan_entity_query = """
            MATCH (e:Entity)
            WHERE e.source_document_id IN $ids
            AND NOT EXISTS {
                MATCH (c:ContentChunk)-[:MENTIONS]->(e)
                WHERE NOT c.document_id IN $ids
            }
            DETACH DELETE e
            """
            await session.run(orphan_entity_query, ids=document_ids)

            # Step 2: Update surviving entities to clear stale source references
            update_stale_entity_refs = """
            MATCH (e:Entity)
            WHERE e.source_document_id IN $ids
            SET e.source_document_id = null, e.source_chunk_id = null
            """
            await session.run(update_stale_entity_refs, ids=document_ids)

            # Step 3: Delete chunks and documents
            query = """
            MATCH (d:SourceDocument)
            WHERE d.id IN $ids
            OPTIONAL MATCH (d)-[:HAS_CHUNK]->(c:ContentChunk)
            DETACH DELETE c, d
            """
            result = await session.run(query, ids=document_ids)
            summary = await result.consume()

            # Step 4: Clean stale relationship source_chunk_id references
            cleanup_rel_refs = """
            MATCH ()-[r]->()
            WHERE r.source_chunk_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (c:ContentChunk {id: r.source_chunk_id})
            }
            SET r.source_chunk_id = null
            """
            await session.run(cleanup_rel_refs)

            return summary.counters.nodes_deleted

    # ==================== Chunk Operations ====================

    async def create_chunk(self, chunk: ContentChunk) -> ContentChunk:
        """
        Create a content chunk node.

        Raises:
            ValueError: If parent document does not exist
        """
        # First verify the parent document exists
        verify_query = "MATCH (d:SourceDocument {id: $document_id}) RETURN d.id"
        async with self.session() as session:
            result = await session.run(verify_query, document_id=chunk.document_id)
            record = await result.single()
            if not record:
                raise ValueError(
                    f"Cannot create chunk: parent document '{chunk.document_id}' does not exist"
                )

        query = """
        MATCH (d:SourceDocument {id: $document_id})
        MERGE (c:ContentChunk {id: $id})
        ON CREATE SET c.created_at = datetime()
        SET c.content = $content,
            c.embedding = $embedding,
            c.page_number = $page_number,
            c.timestamp_start = $timestamp_start,
            c.timestamp_end = $timestamp_end,
            c.chunk_index = $chunk_index,
            c.document_id = $document_id,
            c.convex_chunk_id = $convex_chunk_id,
            c.char_count = $char_count,
            c.word_count = $word_count,
            c.embedding_provider = $embedding_provider,
            c.embedding_model = $embedding_model,
            c.embedding_dimensions = $embedding_dimensions,
            c.embedding_version = $embedding_version
        MERGE (d)-[:HAS_CHUNK]->(c)
        RETURN c
        """
        async with self.session() as session:
            await session.run(query, **chunk.model_dump(exclude={"created_at"}))
        return chunk

    async def create_chunks_batch(self, chunks: list[ContentChunk]) -> list[ContentChunk]:
        """Create multiple chunks in a single transaction."""
        query = """
        UNWIND $chunks AS chunk
        MATCH (d:SourceDocument {id: chunk.document_id})
        MERGE (c:ContentChunk {id: chunk.id})
        ON CREATE SET c.created_at = datetime()
        SET c.content = chunk.content,
            c.embedding = chunk.embedding,
            c.page_number = chunk.page_number,
            c.timestamp_start = chunk.timestamp_start,
            c.timestamp_end = chunk.timestamp_end,
            c.chunk_index = chunk.chunk_index,
            c.document_id = chunk.document_id,
            c.convex_chunk_id = chunk.convex_chunk_id,
            c.char_count = chunk.char_count,
            c.word_count = chunk.word_count,
            c.embedding_provider = chunk.embedding_provider,
            c.embedding_model = chunk.embedding_model,
            c.embedding_dimensions = chunk.embedding_dimensions,
            c.embedding_version = chunk.embedding_version
        MERGE (d)-[:HAS_CHUNK]->(c)
        """
        async with self.session() as session:
            chunks_data = [c.model_dump(exclude={"created_at"}) for c in chunks]
            await session.run(query, chunks=chunks_data)
        return chunks

    async def get_chunks_by_document(self, document_id: str) -> list[ContentChunk]:
        """Get all chunks for a document."""
        query = """
        MATCH (d:SourceDocument {id: $document_id})-[:HAS_CHUNK]->(c:ContentChunk)
        RETURN c ORDER BY c.chunk_index
        """
        async with self.session() as session:
            result = await session.run(query, document_id=document_id)
            chunks = []
            async for record in result:
                # Use _convert_node to handle Neo4j DateTime
                data = self._convert_node(dict(record["c"]))
                chunks.append(ContentChunk(**data))
            return chunks

    # ==================== Entity Operations ====================

    async def create_entity(self, entity: Entity) -> Entity:
        """Create an entity node."""
        query = """
        MERGE (e:Entity {id: $id})
        ON CREATE SET e.created_at = datetime()
        SET e.name = $name,
            e.entity_type = $entity_type,
            e.description = $description,
            e.aliases = $aliases,
            e.properties = $properties,
            e.source_document_id = $source_document_id,
            e.source_chunk_id = $source_chunk_id,
            e.confidence = $confidence,
            e.updated_at = datetime()
        RETURN e
        """
        async with self.session() as session:
            entity_data = entity.model_dump(exclude={"created_at", "updated_at"})
            entity_data["entity_type"] = entity.entity_type.value
            entity_data["properties"] = str(entity.properties)  # Convert dict to string for Neo4j
            await session.run(query, **entity_data)
        return entity

    async def create_entities_batch(self, entities: list[Entity]) -> list[Entity]:
        """Create multiple entities in a single transaction."""
        query = """
        UNWIND $entities AS entity
        MERGE (e:Entity {id: entity.id})
        ON CREATE SET e.created_at = datetime()
        SET e.name = entity.name,
            e.entity_type = entity.entity_type,
            e.description = entity.description,
            e.aliases = entity.aliases,
            e.confidence = entity.confidence,
            e.source_document_id = entity.source_document_id,
            e.source_chunk_id = entity.source_chunk_id,
            e.updated_at = datetime()
        """
        async with self.session() as session:
            entities_data = []
            for e in entities:
                data = e.model_dump(exclude={"created_at", "updated_at", "properties"})
                data["entity_type"] = e.entity_type.value
                entities_data.append(data)
            await session.run(query, entities=entities_data)
        return entities

    async def link_entity_to_chunk(self, entity_id: str, chunk_id: str) -> None:
        """Create MENTIONS relationship between chunk and entity."""
        query = """
        MATCH (c:ContentChunk {id: $chunk_id})
        MATCH (e:Entity {id: $entity_id})
        MERGE (c)-[:MENTIONS]->(e)
        """
        async with self.session() as session:
            await session.run(query, chunk_id=chunk_id, entity_id=entity_id)

    async def link_entities_to_chunks_batch(self, links: list[tuple[str, str]]) -> None:
        """
        Create MENTIONS relationships between chunks and entities in batch.

        This is significantly more efficient than calling link_entity_to_chunk
        repeatedly, reducing N database round-trips to 1.

        Args:
            links: List of (entity_id, chunk_id) tuples

        Example:
            >>> await client.link_entities_to_chunks_batch([
            ...     ("entity_1", "chunk_1"),
            ...     ("entity_2", "chunk_1"),
            ...     ("entity_3", "chunk_2"),
            ... ])
        """
        if not links:
            return

        query = """
        UNWIND $links AS link
        MATCH (c:ContentChunk {id: link.chunk_id})
        MATCH (e:Entity {id: link.entity_id})
        MERGE (c)-[:MENTIONS]->(e)
        """
        links_data = [
            {"entity_id": entity_id, "chunk_id": chunk_id} for entity_id, chunk_id in links
        ]
        async with self.session() as session:
            await session.run(query, links=links_data)

    # ==================== Relationship Operations ====================

    async def create_relationship(self, relationship: Relationship) -> Relationship:
        """Create a relationship between two entities."""
        query = f"""
        MATCH (source:Entity {{id: $source_id}})
        MATCH (target:Entity {{id: $target_id}})
        MERGE (source)-[r:{relationship.relation_type.value}]->(target)
        SET r.description = $description,
            r.confidence = $confidence,
            r.source_chunk_id = $source_chunk_id
        RETURN r
        """
        async with self.session() as session:
            await session.run(
                query,
                source_id=relationship.source_id,
                target_id=relationship.target_id,
                description=relationship.description,
                confidence=relationship.confidence,
                source_chunk_id=relationship.source_chunk_id,
            )
        return relationship

    async def create_relationships_batch(
        self, relationships: list[Relationship]
    ) -> list[Relationship]:
        """
        Create multiple relationships between entities in batch.

        This is significantly more efficient than calling create_relationship
        repeatedly, reducing N database round-trips to a few grouped by type.

        Args:
            relationships: List of Relationship objects to create

        Returns:
            The same list of relationships

        Example:
            >>> await client.create_relationships_batch([
            ...     Relationship(source_id="e1", target_id="e2", relation_type=RelationType.RELATED_TO),
            ...     Relationship(source_id="e2", target_id="e3", relation_type=RelationType.PART_OF),
            ... ])
        """
        if not relationships:
            return relationships

        # Group relationships by type for efficient batch processing
        by_type: dict[str, list[Relationship]] = {}
        for rel in relationships:
            rel_type = rel.relation_type.value
            if rel_type not in by_type:
                by_type[rel_type] = []
            by_type[rel_type].append(rel)

        # Process each type in batch
        async with self.session() as session:
            for rel_type, rels in by_type.items():
                query = f"""
                UNWIND $rels AS rel
                MATCH (source:Entity {{id: rel.source_id}})
                MATCH (target:Entity {{id: rel.target_id}})
                MERGE (source)-[r:{rel_type}]->(target)
                SET r.description = rel.description,
                    r.confidence = rel.confidence,
                    r.source_chunk_id = rel.source_chunk_id
                """
                rels_data = [
                    {
                        "source_id": r.source_id,
                        "target_id": r.target_id,
                        "description": r.description,
                        "confidence": r.confidence,
                        "source_chunk_id": r.source_chunk_id,
                    }
                    for r in rels
                ]
                await session.run(query, rels=rels_data)

        return relationships

    # ==================== Vector Search ====================

    async def vector_search(
        self,
        query_embedding: list[float],
        top_k: int = 10,
        min_score: float = 0.5,
        embedding_provider: str | None = None,
        embedding_version: str | None = None,
    ) -> list[tuple[ContentChunk, float]]:
        """
        Perform vector similarity search on chunks.

        Args:
            query_embedding: Query vector
            top_k: Number of results
            min_score: Minimum similarity score

        Returns:
            List of (chunk, score) tuples
        """
        query = """
        CALL db.index.vector.queryNodes('chunk_embeddings', $top_k, $embedding)
        YIELD node, score
        WHERE score >= $min_score
          AND (
            $embedding_provider IS NULL
            OR node.embedding_provider IS NULL
            OR node.embedding_provider = $embedding_provider
          )
          AND (
            $embedding_version IS NULL
            OR node.embedding_version IS NULL
            OR node.embedding_version = $embedding_version
          )
        RETURN node, score
        ORDER BY score DESC
        """
        async with self.session() as session:
            result = await session.run(
                query,
                embedding=query_embedding,
                top_k=top_k,
                min_score=min_score,
                embedding_provider=embedding_provider,
                embedding_version=embedding_version,
            )
            results = []
            async for record in result:
                chunk = ContentChunk(**self._convert_node(dict(record["node"])))
                score = record["score"]
                results.append((chunk, score))
            return results

    # ==================== Graph Traversal ====================

    async def get_related_entities(
        self, entity_id: str, max_depth: int = 2, limit: int = 50
    ) -> GraphQueryResult:
        """
        Get entities related to a given entity.

        Args:
            entity_id: Starting entity ID
            max_depth: Maximum traversal depth
            limit: Maximum number of results

        Returns:
            GraphQueryResult with related nodes and relationships
        """
        query = f"""
        MATCH path = (start:Entity {{id: $entity_id}})-[r*1..{max_depth}]-(related:Entity)
        WITH start, related, relationships(path) AS rels
        LIMIT $limit
        RETURN DISTINCT start, related, rels
        """
        async with self.session() as session:
            result = await session.run(query, entity_id=entity_id, limit=limit)

            nodes = []
            relationships = []
            seen_ids = set()

            async for record in result:
                for entity in [record["start"], record["related"]]:
                    if entity["id"] not in seen_ids:
                        data = self._convert_node(dict(entity))
                        nodes.append(Entity(**data))
                        seen_ids.add(entity["id"])

            return GraphQueryResult(nodes=nodes, relationships=relationships)

    async def get_chunk_context(
        self,
        chunk_id: str,
        include_adjacent: bool = True,
        include_entities: bool = True,
    ) -> dict:
        """
        Get full context for a chunk including related information.

        Args:
            chunk_id: Chunk ID
            include_adjacent: Include adjacent chunks
            include_entities: Include mentioned entities

        Returns:
            Context dictionary
        """
        context = {
            "chunk": None,
            "document": None,
            "adjacent_chunks": [],
            "entities": [],
        }

        # Get chunk and document
        query = """
        MATCH (d:SourceDocument)-[:HAS_CHUNK]->(c:ContentChunk {id: $chunk_id})
        RETURN c, d
        """
        async with self.session() as session:
            result = await session.run(query, chunk_id=chunk_id)
            record = await result.single()
            if record:
                context["chunk"] = ContentChunk(**self._convert_node(dict(record["c"])))
                context["document"] = SourceDocument(**self._convert_node(dict(record["d"])))

            if include_adjacent and context["chunk"]:
                # Get adjacent chunks
                adj_query = """
                MATCH (d:SourceDocument {id: $doc_id})-[:HAS_CHUNK]->(c:ContentChunk)
                WHERE c.chunk_index IN [$prev_idx, $next_idx]
                RETURN c ORDER BY c.chunk_index
                """
                adj_result = await session.run(
                    adj_query,
                    doc_id=context["chunk"].document_id,
                    prev_idx=context["chunk"].chunk_index - 1,
                    next_idx=context["chunk"].chunk_index + 1,
                )
                async for adj_record in adj_result:
                    context["adjacent_chunks"].append(
                        ContentChunk(**self._convert_node(dict(adj_record["c"])))
                    )

            if include_entities:
                # Get mentioned entities
                ent_query = """
                MATCH (c:ContentChunk {id: $chunk_id})-[:MENTIONS]->(e:Entity)
                RETURN e
                """
                ent_result = await session.run(ent_query, chunk_id=chunk_id)
                async for ent_record in ent_result:
                    context["entities"].append(Entity(**self._convert_node(dict(ent_record["e"]))))

        return context

    async def fulltext_search(
        self, query_text: str, limit: int = 10
    ) -> list[tuple[ContentChunk, float]]:
        """
        Perform fulltext search on chunk content.

        Args:
            query_text: Search query
            limit: Maximum results

        Returns:
            List of (chunk, score) tuples
        """
        query = """
        CALL db.index.fulltext.queryNodes('chunk_content', $query_text)
        YIELD node, score
        RETURN node, score
        LIMIT $limit
        """
        async with self.session() as session:
            result = await session.run(query, query_text=query_text, limit=limit)
            results = []
            async for record in result:
                chunk = ContentChunk(**self._convert_node(dict(record["node"])))
                score = record["score"]
                results.append((chunk, score))
            return results

    # ==================== Entity Relationship Queries ====================

    async def get_entity_relationships(
        self,
        document_id: str | None = None,
        entity_ids: list[str] | None = None,
        relation_types: list[str] | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """
        Get entity-to-entity relationships for visualization.

        Queries relationships between Entity nodes, optionally filtered by
        document, entity IDs, or relationship types.

        Args:
            document_id: Filter to entities from a specific document.
            entity_ids: Filter to specific entity IDs.
            relation_types: Filter to specific relationship types.
            limit: Maximum number of relationships to return.

        Returns:
            List of relationship dictionaries with source, target, and type info.

        Example:
            >>> relationships = await client.get_entity_relationships(
            ...     document_id="doc_123",
            ...     limit=50
            ... )
            >>> for rel in relationships:
            ...     print(f"{rel['source_name']} --{rel['type']}--> {rel['target_name']}")
        """
        # Build dynamic query based on filters
        where_clauses = []
        params: dict = {"limit": limit}

        if document_id:
            where_clauses.append("e1.source_document_id = $document_id")
            params["document_id"] = document_id

        if entity_ids:
            where_clauses.append("(e1.id IN $entity_ids OR e2.id IN $entity_ids)")
            params["entity_ids"] = entity_ids

        where_clause = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        # Query all entity-to-entity relationships (excluding MENTIONS which is chunk->entity)
        query = f"""
        MATCH (e1:Entity)-[r]->(e2:Entity)
        {where_clause}
        RETURN e1.id as source_id, e1.name as source_name, e1.entity_type as source_type,
               type(r) as relation_type, r.description as description, r.confidence as confidence,
               e2.id as target_id, e2.name as target_name, e2.entity_type as target_type
        LIMIT $limit
        """

        async with self.session() as session:
            result = await session.run(query, **params)
            relationships = []

            async for record in result:
                rel_type = record["relation_type"]
                # Filter by relation_types if specified
                if relation_types and rel_type not in relation_types:
                    continue

                relationships.append(
                    {
                        "source_id": record["source_id"],
                        "source_name": record["source_name"],
                        "source_type": record["source_type"],
                        "relation_type": rel_type,
                        "description": record["description"],
                        "confidence": record["confidence"] or 1.0,
                        "target_id": record["target_id"],
                        "target_name": record["target_name"],
                        "target_type": record["target_type"],
                    }
                )

            return relationships

    async def get_document_graph(
        self,
        document_id: str,
        include_chunks: bool = False,
        max_entities: int = 100,
    ) -> dict:
        """
        Get complete graph data for a document for visualization.

        Returns all entities, their relationships, and optionally chunks
        in a format suitable for graph visualization libraries.

        Args:
            document_id: Document ID to get graph for.
            include_chunks: Whether to include chunk nodes.
            max_entities: Maximum number of entity nodes.

        Returns:
            Dictionary with 'nodes' and 'edges' lists for visualization.

        Example:
            >>> graph = await client.get_document_graph("doc_123")
            >>> print(f"Nodes: {len(graph['nodes'])}, Edges: {len(graph['edges'])}")
        """
        nodes = []
        edges = []
        seen_node_ids: set[str] = set()

        async with self.session() as session:
            # Get document
            doc_query = """
            MATCH (d:SourceDocument {id: $document_id})
            RETURN d
            """
            doc_result = await session.run(doc_query, document_id=document_id)
            doc_record = await doc_result.single()
            if doc_record:
                doc = doc_record["d"]
                nodes.append(
                    {
                        "id": doc["id"],
                        "label": doc.get("filename", doc["id"]),
                        "type": "document",
                        "color": "#3B82F6",  # Blue
                        "size": 24,
                    }
                )
                seen_node_ids.add(doc["id"])

            # Get entities for this document
            entity_query = """
            MATCH (d:SourceDocument {id: $document_id})-[:HAS_CHUNK]->
                  (c:ContentChunk)-[:MENTIONS]->(e:Entity)
            RETURN DISTINCT e
            LIMIT $max_entities
            """
            entity_result = await session.run(
                entity_query, document_id=document_id, max_entities=max_entities
            )

            entity_colors = {
                "PERSON": "#EF4444",  # Red
                "ORGANIZATION": "#10B981",  # Green
                "LOCATION": "#F59E0B",  # Yellow
                "DATE": "#8B5CF6",  # Purple
                "EVENT": "#EC4899",  # Pink
                "CONCEPT": "#06B6D4",  # Cyan
                "PRODUCT": "#F97316",  # Orange
                "TECHNOLOGY": "#6366F1",  # Indigo
                "OTHER": "#6B7280",  # Gray
            }

            async for record in entity_result:
                entity = record["e"]
                entity_id = entity["id"]
                if entity_id not in seen_node_ids:
                    entity_type = entity.get("entity_type", "OTHER")
                    nodes.append(
                        {
                            "id": entity_id,
                            "label": entity["name"],
                            "type": "entity",
                            "entityType": entity_type,
                            "color": entity_colors.get(entity_type, "#6B7280"),
                            "size": 16,
                            "description": entity.get("description"),
                        }
                    )
                    seen_node_ids.add(entity_id)

            # Get entity-to-entity relationships
            rel_query = """
            MATCH (d:SourceDocument {id: $document_id})-[:HAS_CHUNK]->
                  (c:ContentChunk)-[:MENTIONS]->(e1:Entity)
            MATCH (e1)-[r]->(e2:Entity)
            WHERE type(r) <> 'MENTIONS'
            RETURN DISTINCT e1.id as source, type(r) as rel_type,
                   r.description as description, r.confidence as confidence,
                   e2.id as target
            """
            rel_result = await session.run(rel_query, document_id=document_id)
            seen_edges: set[tuple] = set()

            async for record in rel_result:
                edge_key = (record["source"], record["rel_type"], record["target"])
                if edge_key not in seen_edges:
                    edges.append(
                        {
                            "source": record["source"],
                            "target": record["target"],
                            "type": record["rel_type"],
                            "label": record["description"] or record["rel_type"],
                            "confidence": record["confidence"] or 1.0,
                        }
                    )
                    seen_edges.add(edge_key)

            # Optionally include chunks
            if include_chunks:
                chunk_query = """
                MATCH (d:SourceDocument {id: $document_id})-[:HAS_CHUNK]->(c:ContentChunk)
                RETURN c
                ORDER BY c.chunk_index
                """
                chunk_result = await session.run(chunk_query, document_id=document_id)

                async for record in chunk_result:
                    chunk = record["c"]
                    chunk_id = chunk["id"]
                    if chunk_id not in seen_node_ids:
                        nodes.append(
                            {
                                "id": chunk_id,
                                "label": f"Chunk {chunk.get('chunk_index', '?')}",
                                "type": "chunk",
                                "color": "#9CA3AF",  # Gray
                                "size": 8,
                                "content": chunk.get("content", "")[:100] + "...",
                            }
                        )
                        seen_node_ids.add(chunk_id)

                        # Add edge from document to chunk
                        edges.append(
                            {
                                "source": document_id,
                                "target": chunk_id,
                                "type": "HAS_CHUNK",
                                "label": "has chunk",
                            }
                        )

                # Add chunk->entity MENTIONS edges
                mentions_query = """
                MATCH (d:SourceDocument {id: $document_id})-[:HAS_CHUNK]->
                      (c:ContentChunk)-[:MENTIONS]->(e:Entity)
                RETURN c.id as chunk_id, e.id as entity_id
                """
                mentions_result = await session.run(mentions_query, document_id=document_id)

                async for record in mentions_result:
                    edges.append(
                        {
                            "source": record["chunk_id"],
                            "target": record["entity_id"],
                            "type": "MENTIONS",
                            "label": "mentions",
                        }
                    )

        return {
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "node_count": len(nodes),
                "edge_count": len(edges),
                "entity_count": sum(1 for n in nodes if n["type"] == "entity"),
                "relationship_count": sum(
                    1 for e in edges if e["type"] not in ["HAS_CHUNK", "MENTIONS"]
                ),
            },
        }

    # ==================== Maintenance Operations ====================

    async def cleanup_orphaned_data(self) -> dict[str, int]:
        """
        Find and delete orphaned data in the knowledge graph.

        This maintenance function cleans up:
        1. Chunks without parent documents (orphaned chunks)
        2. Entities without any MENTIONS relationships (orphaned entities)
        3. Stale source_document_id/source_chunk_id references on entities
        4. Stale source_chunk_id references on relationships

        Returns:
            Dictionary with counts of cleaned items
        """
        cleanup_stats = {
            "orphaned_chunks_deleted": 0,
            "orphaned_entities_deleted": 0,
            "stale_entity_refs_cleared": 0,
            "stale_relationship_refs_cleared": 0,
        }

        async with self.session() as session:
            # 1. Delete orphaned chunks (chunks without parent documents)
            orphan_chunks_query = """
            MATCH (c:ContentChunk)
            WHERE c.document_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (d:SourceDocument {id: c.document_id})
            }
            DETACH DELETE c
            RETURN count(c) as count
            """
            result = await session.run(orphan_chunks_query)
            record = await result.single()
            cleanup_stats["orphaned_chunks_deleted"] = record["count"] if record else 0

            # 2. Delete orphaned entities (entities with no MENTIONS relationships from chunks)
            # These are entities that exist but are not mentioned by any content chunk
            orphan_entities_query = """
            MATCH (e:Entity)
            WHERE NOT EXISTS {
                MATCH (:ContentChunk)-[:MENTIONS]->(e)
            }
            DETACH DELETE e
            RETURN count(e) as count
            """
            result = await session.run(orphan_entities_query)
            record = await result.single()
            cleanup_stats["orphaned_entities_deleted"] = record["count"] if record else 0

            # 3. Clear stale source_document_id references on entities
            stale_entity_doc_refs = """
            MATCH (e:Entity)
            WHERE e.source_document_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (d:SourceDocument {id: e.source_document_id})
            }
            SET e.source_document_id = null
            RETURN count(e) as count
            """
            result = await session.run(stale_entity_doc_refs)
            record = await result.single()
            cleanup_stats["stale_entity_refs_cleared"] = record["count"] if record else 0

            # 4. Clear stale source_chunk_id references on entities
            stale_entity_chunk_refs = """
            MATCH (e:Entity)
            WHERE e.source_chunk_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (c:ContentChunk {id: e.source_chunk_id})
            }
            SET e.source_chunk_id = null
            RETURN count(e) as count
            """
            result = await session.run(stale_entity_chunk_refs)
            record = await result.single()
            cleanup_stats["stale_entity_refs_cleared"] += record["count"] if record else 0

            # 5. Clear stale source_chunk_id references on relationships
            stale_rel_refs = """
            MATCH ()-[r]->()
            WHERE r.source_chunk_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (c:ContentChunk {id: r.source_chunk_id})
            }
            SET r.source_chunk_id = null
            RETURN count(r) as count
            """
            result = await session.run(stale_rel_refs)
            record = await result.single()
            cleanup_stats["stale_relationship_refs_cleared"] = record["count"] if record else 0

        total_cleaned = sum(cleanup_stats.values())
        if total_cleaned > 0:
            logger.info(f"Orphaned data cleanup completed: {cleanup_stats}")
        else:
            logger.info("No orphaned data found during cleanup")

        return cleanup_stats

    async def get_data_consistency_report(self) -> dict[str, Any]:
        """
        Generate a data consistency report for the knowledge graph.

        Returns:
            Dictionary with consistency check results
        """
        report = {
            "orphaned_chunks": 0,
            "orphaned_entities": 0,
            "stale_entity_document_refs": 0,
            "stale_entity_chunk_refs": 0,
            "stale_relationship_refs": 0,
            "is_consistent": True,
        }

        async with self.session() as session:
            # Count orphaned chunks
            orphan_chunks = """
            MATCH (c:ContentChunk)
            WHERE c.document_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (d:SourceDocument {id: c.document_id})
            }
            RETURN count(c) as count
            """
            result = await session.run(orphan_chunks)
            record = await result.single()
            report["orphaned_chunks"] = record["count"] if record else 0

            # Count orphaned entities
            orphan_entities = """
            MATCH (e:Entity)
            WHERE NOT EXISTS {
                MATCH (:ContentChunk)-[:MENTIONS]->(e)
            }
            AND NOT EXISTS {
                MATCH (e)-[]-()
            }
            RETURN count(e) as count
            """
            result = await session.run(orphan_entities)
            record = await result.single()
            report["orphaned_entities"] = record["count"] if record else 0

            # Count stale entity document references
            stale_entity_doc = """
            MATCH (e:Entity)
            WHERE e.source_document_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (d:SourceDocument {id: e.source_document_id})
            }
            RETURN count(e) as count
            """
            result = await session.run(stale_entity_doc)
            record = await result.single()
            report["stale_entity_document_refs"] = record["count"] if record else 0

            # Count stale entity chunk references
            stale_entity_chunk = """
            MATCH (e:Entity)
            WHERE e.source_chunk_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (c:ContentChunk {id: e.source_chunk_id})
            }
            RETURN count(e) as count
            """
            result = await session.run(stale_entity_chunk)
            record = await result.single()
            report["stale_entity_chunk_refs"] = record["count"] if record else 0

            # Count stale relationship references
            stale_rel = """
            MATCH ()-[r]->()
            WHERE r.source_chunk_id IS NOT NULL
            AND NOT EXISTS {
                MATCH (c:ContentChunk {id: r.source_chunk_id})
            }
            RETURN count(r) as count
            """
            result = await session.run(stale_rel)
            record = await result.single()
            report["stale_relationship_refs"] = record["count"] if record else 0

        # Determine if data is consistent
        report["is_consistent"] = all(report[key] == 0 for key in report if key != "is_consistent")

        return report


# Singleton instance
neo4j_client = Neo4jClient()
