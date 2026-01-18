"""
Knowledge graph builder that orchestrates the construction of the graph.
Coordinates entity extraction, chunk storage, and relationship creation.
"""

import logging
from typing import Optional

from ..ingestion.connectors.base import ParserResult
from ..processing.chunking import (
    ChunkingStrategy,
    SemanticChunker,
    TextChunker,
    get_chunker,
)
from ..processing.embeddings import EmbeddingGenerator, embedding_generator
from .entity_extractor import EntityExtractor, entity_extractor
from .models import (
    ContentChunk,
    Entity,
    Relationship,
    RelationType,
    SourceDocument,
    Triple,
)
from .neo4j_client import Neo4jClient, neo4j_client

logger = logging.getLogger(__name__)


class GraphBuilder:
    """
    Orchestrates the construction of the knowledge graph.
    Handles chunking, embedding, entity extraction, and storage.
    """

    def __init__(
        self,
        neo4j: Neo4jClient = None,
        chunker: TextChunker | SemanticChunker = None,
        embedder: EmbeddingGenerator = None,
        extractor: EntityExtractor = None,
        chunking_strategy: ChunkingStrategy = ChunkingStrategy.PARAGRAPH,
    ):
        """
        Initialize graph builder.

        Args:
            neo4j: Neo4j client instance
            chunker: Text chunker instance
            embedder: Embedding generator instance
            extractor: Entity extractor instance
            chunking_strategy: Strategy for text chunking
        """
        self.neo4j = neo4j or neo4j_client
        self.chunker = chunker or get_chunker(chunking_strategy)
        self.embedder = embedder or embedding_generator
        self.extractor = extractor or entity_extractor
        self.chunking_strategy = chunking_strategy

    async def build_from_parser_result(
        self,
        result: ParserResult,
        document_id: str,
        filename: str,
        file_type: str,
        user_id: Optional[str] = None,
        convex_document_id: Optional[str] = None,
        convex_storage_id: Optional[str] = None,
        extract_entities: bool = True,
    ) -> SourceDocument:
        """
        Build knowledge graph from a parser result.

        Args:
            result: Parsed content result
            document_id: Unique document ID
            filename: Original filename
            file_type: File type
            user_id: User who owns the document
            convex_document_id: Convex document reference
            convex_storage_id: Convex storage reference
            extract_entities: Whether to extract entities

        Returns:
            Created SourceDocument
        """
        logger.info(f"Building knowledge graph for: {filename}")

        # Create source document
        document = SourceDocument(
            id=document_id,
            filename=filename,
            file_type=file_type,
            convex_document_id=convex_document_id,
            convex_storage_id=convex_storage_id,
            user_id=user_id or result.metadata.get("user_id"),
            title=result.metadata.get("title"),
            author=result.metadata.get("author"),
            page_count=result.metadata.get("page_count"),
            duration=result.metadata.get("duration_seconds"),
            url=result.metadata.get("url"),
            status="processing",
        )

        await self.neo4j.create_document(document)

        try:
            # Process content into chunks
            all_chunks = []
            use_semantic = self.chunking_strategy == ChunkingStrategy.SEMANTIC

            for content in result.contents:
                # Use async chunking for semantic, sync for others
                if use_semantic and hasattr(self.chunker, "chunk_text"):
                    chunks = await self.chunker.chunk_text(
                        text=content.content,
                        source_id=content.source_path,
                        document_id=document_id,
                        page_number=content.page_number,
                    )
                else:
                    chunks = self.chunker.chunk_text(
                        text=content.content,
                        source_id=content.source_path,
                        document_id=document_id,
                        page_number=content.page_number,
                    )

                # Add timestamp info for audio/video
                if content.timestamp_start is not None:
                    for chunk in chunks:
                        chunk.timestamp_start = content.timestamp_start
                        chunk.timestamp_end = content.timestamp_end

                all_chunks.extend(chunks)

            logger.info(f"Created {len(all_chunks)} chunks")

            # Generate embeddings
            chunk_embeddings = await self.embedder.embed_chunks(all_chunks)

            # Create ContentChunk objects
            content_chunks = []
            for chunk, embedding in chunk_embeddings:
                content_chunk = ContentChunk(
                    id=f"{document_id}_chunk_{chunk.chunk_index}",
                    content=chunk.content,
                    embedding=embedding,
                    page_number=chunk.page_number,
                    timestamp_start=chunk.timestamp_start,
                    timestamp_end=chunk.timestamp_end,
                    chunk_index=chunk.chunk_index,
                    document_id=document_id,
                    char_count=chunk.char_count,
                    word_count=chunk.word_count,
                )
                content_chunks.append(content_chunk)

            # Store chunks in Neo4j
            await self.neo4j.create_chunks_batch(content_chunks)
            logger.info(f"Stored {len(content_chunks)} chunks in Neo4j")

            # Extract entities if enabled
            entity_count = 0
            if extract_entities:
                texts = [chunk.content for chunk in content_chunks]
                entities, triples = await self.extractor.extract_entities_batch(
                    texts, source_document_id=document_id
                )

                if entities:
                    await self.neo4j.create_entities_batch(entities)
                    entity_count = len(entities)
                    logger.info(f"Created {entity_count} entities")

                    # Link entities to chunks in batch (fixes N+1 query problem)
                    entity_chunk_links = [
                        (entity.id, entity.source_chunk_id)
                        for entity in entities
                        if entity.source_chunk_id
                    ]
                    if entity_chunk_links:
                        await self.neo4j.link_entities_to_chunks_batch(entity_chunk_links)

                    # Create relationships from triples in batch
                    relationships = []
                    for triple in triples:
                        rel = self._create_relationship_from_triple_sync(triple, entities)
                        if rel:
                            relationships.append(rel)
                    if relationships:
                        await self.neo4j.create_relationships_batch(relationships)

            # Update document status
            await self.neo4j.update_document_status(
                document_id,
                status="completed",
                chunk_count=len(content_chunks),
                entity_count=entity_count,
            )

            document.status = "completed"
            document.chunk_count = len(content_chunks)
            document.entity_count = entity_count

            logger.info(f"Knowledge graph built for: {filename}")
            return document

        except Exception as e:
            logger.exception(f"Error building knowledge graph: {e}")
            # Rollback: Delete partially created document and all associated data
            try:
                logger.warning(f"Rolling back partial data for document: {document_id}")
                await self.neo4j.delete_document(document_id)
                logger.info(f"Rollback completed for document: {document_id}")
            except Exception as rollback_error:
                # If rollback fails, at least mark the document as failed
                logger.error(f"Rollback failed for document {document_id}: {rollback_error}")
                try:
                    await self.neo4j.update_document_status(document_id, status="failed")
                except Exception:
                    pass  # Document may not exist if creation itself failed
            raise

    async def build_from_existing_document(
        self,
        document_id: str,
        extract_entities: bool = True,
        similarity_threshold: float = 0.8,
    ) -> dict:
        """
        Build knowledge graph from an existing document in Neo4j.

        Args:
            document_id: Document ID
            extract_entities: Whether to extract entities
            similarity_threshold: Threshold for similarity edges

        Returns:
            Statistics about created nodes and edges
        """
        logger.info(f"Building knowledge graph for existing document: {document_id}")

        # Get chunks
        chunks = await self.neo4j.get_chunks_by_document(document_id)
        if not chunks:
            raise ValueError(f"No chunks found for document {document_id}")

        stats = {
            "node_count": 0,
            "relationship_count": 0,
            "entity_count": 0,
        }

        # Extract entities
        if extract_entities:
            texts = [chunk.content for chunk in chunks]
            entities, triples = await self.extractor.extract_entities_batch(
                texts, source_document_id=document_id
            )

            if entities:
                await self.neo4j.create_entities_batch(entities)
                stats["entity_count"] = len(entities)
                stats["node_count"] += len(entities)

                # Link entities to chunks in batch
                entity_chunk_links = [
                    (entity.id, entity.source_chunk_id)
                    for entity in entities
                    if entity.source_chunk_id
                ]
                if entity_chunk_links:
                    await self.neo4j.link_entities_to_chunks_batch(entity_chunk_links)
                    stats["relationship_count"] += len(entity_chunk_links)

                # Create relationships from triples in batch
                relationships = []
                for triple in triples:
                    rel = self._create_relationship_from_triple_sync(triple, entities)
                    if rel:
                        relationships.append(rel)
                if relationships:
                    await self.neo4j.create_relationships_batch(relationships)
                    stats["relationship_count"] += len(relationships)

        # Add similarity edges
        sim_edges = await self.add_chunk_similarity_edges(document_id, similarity_threshold)
        stats["relationship_count"] += sim_edges

        # Update document status
        await self.neo4j.update_document_status(
            document_id, status="completed", entity_count=stats["entity_count"]
        )

        return stats

    async def _create_relationship_from_triple(
        self, triple: Triple, entities: list[Entity]
    ) -> None:
        """Create a relationship from a triple."""
        # Find entity IDs
        subject_id = None
        object_id = None

        for entity in entities:
            if entity.name.lower() == triple.subject.lower():
                subject_id = entity.id
            if entity.name.lower() == triple.object.lower():
                object_id = entity.id

        if not subject_id or not object_id:
            return

        # Determine relationship type
        relation_type = self._map_predicate_to_relation(triple.predicate)

        relationship = Relationship(
            source_id=subject_id,
            target_id=object_id,
            relation_type=relation_type,
            description=triple.predicate,
            source_chunk_id=triple.source_chunk_id,
            confidence=triple.confidence,
        )

        await self.neo4j.create_relationship(relationship)

    def _create_relationship_from_triple_sync(
        self, triple: Triple, entities: list[Entity]
    ) -> Optional[Relationship]:
        """
        Create a Relationship object from a triple (without saving to DB).

        This is used for batch relationship creation to avoid N+1 queries.

        Args:
            triple: The triple to convert
            entities: List of entities to find subject/object IDs

        Returns:
            Relationship object or None if subject/object not found
        """
        # Find entity IDs
        subject_id = None
        object_id = None

        for entity in entities:
            if entity.name.lower() == triple.subject.lower():
                subject_id = entity.id
            if entity.name.lower() == triple.object.lower():
                object_id = entity.id

        if not subject_id or not object_id:
            return None

        # Determine relationship type
        relation_type = self._map_predicate_to_relation(triple.predicate)

        return Relationship(
            source_id=subject_id,
            target_id=object_id,
            relation_type=relation_type,
            description=triple.predicate,
            source_chunk_id=triple.source_chunk_id,
            confidence=triple.confidence,
        )

    def _map_predicate_to_relation(self, predicate: str) -> RelationType:
        """Map a predicate string to a RelationType."""
        predicate_lower = predicate.lower()

        mappings = {
            "works for": RelationType.WORKS_FOR,
            "employed by": RelationType.WORKS_FOR,
            "located in": RelationType.LOCATED_IN,
            "based in": RelationType.LOCATED_IN,
            "part of": RelationType.PART_OF,
            "belongs to": RelationType.PART_OF,
            "created by": RelationType.CREATED_BY,
            "authored by": RelationType.CREATED_BY,
            "developed by": RelationType.CREATED_BY,
            "refers to": RelationType.REFERS_TO,
            "mentions": RelationType.MENTIONS,
            "occurred on": RelationType.OCCURRED_ON,
            "happened on": RelationType.OCCURRED_ON,
        }

        for key, relation in mappings.items():
            if key in predicate_lower:
                return relation

        return RelationType.RELATED_TO

    async def add_chunk_similarity_edges(
        self, document_id: str, similarity_threshold: float = 0.8
    ) -> int:
        """
        Create SIMILAR_TO relationships between similar chunks.

        Uses batch operations to avoid N+1 query problem.

        Args:
            document_id: Document to process
            similarity_threshold: Minimum similarity for edge creation

        Returns:
            Number of edges created
        """
        chunks = await self.neo4j.get_chunks_by_document(document_id)

        if len(chunks) < 2:
            return 0

        # Collect all relationships that meet the threshold
        relationships = []
        for i, chunk1 in enumerate(chunks):
            for chunk2 in chunks[i + 1 :]:
                similarity = self.embedder.compute_similarity(chunk1.embedding, chunk2.embedding)

                if similarity >= similarity_threshold:
                    relationship = Relationship(
                        source_id=chunk1.id,
                        target_id=chunk2.id,
                        relation_type=RelationType.SIMILAR_TO,
                        confidence=similarity,
                    )
                    relationships.append(relationship)

        # Create all relationships in batch
        if relationships:
            await self.neo4j.create_relationships_batch(relationships)

        return len(relationships)


# Default instance
graph_builder = GraphBuilder()
