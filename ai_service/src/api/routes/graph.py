"""
Graph visualization API routes for the frontend graph viewer.
Provides data for react-force-graph visualization.
"""

import logging
from typing import Any, List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from ...knowledge_graph.entity_extractor import entity_extractor
from ...knowledge_graph.graph_builder import graph_builder
from ...knowledge_graph.models import EntityType
from ...knowledge_graph.neo4j_client import neo4j_client
from ...middleware.auth import get_request_user_context

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/graph", tags=["graph"])


def _resolve_effective_user_id(request: Request, user_id: str | None = None) -> str | None:
    """Resolve user ID from auth context when available."""
    user_context = get_request_user_context(request)
    if user_context:
        return user_context.user_id
    return user_id


class GraphNode(BaseModel):
    """Node in the visualization graph."""

    model_config = ConfigDict(populate_by_name=True)

    id: str
    label: str
    type: str
    size: float = 1.0
    color: Optional[str] = None
    metadata: dict = {}


class GraphLink(BaseModel):
    """Link between nodes in the visualization graph."""

    model_config = ConfigDict(populate_by_name=True)

    source: str
    target: str
    label: str
    weight: float = 1.0


class GraphData(BaseModel):
    """Complete graph data for visualization."""

    model_config = ConfigDict(populate_by_name=True)

    nodes: List[GraphNode]
    links: List[GraphLink]
    stats: dict = {}


class ChunkInput(BaseModel):
    """Input chunk for entity extraction."""

    model_config = ConfigDict(populate_by_name=True)

    id: str
    content: str


class ExtractEntitiesRequest(BaseModel):
    """Request to extract entities from chunks."""

    model_config = ConfigDict(populate_by_name=True)

    document_id: str = Field(..., alias="documentId")
    chunks: List[ChunkInput]


class BuildGraphRequest(BaseModel):
    """Request to build knowledge graph from existing document."""

    model_config = ConfigDict(populate_by_name=True)

    document_id: str = Field(..., alias="documentId")


class EntityExtractionResponse(BaseModel):
    """Response from entity extraction."""

    model_config = ConfigDict(populate_by_name=True)

    entities: List[dict]
    triples: List[dict]
    entity_count: int = Field(..., alias="entityCount")


class BuildGraphResponse(BaseModel):
    """Response from graph building."""

    model_config = ConfigDict(populate_by_name=True)

    success: bool
    node_count: int = Field(..., alias="nodeCount")
    relationship_count: int = Field(..., alias="relationshipCount")
    entity_count: int = Field(..., alias="entityCount")


@router.post("/extract-entities", response_model=EntityExtractionResponse)
async def extract_entities(request: ExtractEntitiesRequest):
    """
    Extract entities from provided text chunks.

    Returns the extracted entities and relationships without storing them.
    This allows for preview or external storage (e.g. in Convex).
    """
    try:
        texts = [c.content for c in request.chunks]
        entities, triples = await entity_extractor.extract_entities_batch(
            texts, source_document_id=request.document_id
        )

        # Map entities to include chunk IDs
        # Since extract_entities_batch returns entities with generated IDs,
        # we need to ensure we map them back to chunks if possible.
        # But extract_entities_batch creates entities with source_chunk_id set
        # if we provided chunk IDs. Wait, we passed just texts.
        # The batch method uses indices.

        # Let's fix this mapping.
        # Ideally we should pass chunk IDs to extractor, but it takes texts.
        # However, the extractor assigns source_chunk_id based on index or generates one.
        # In `entity_extractor.py`:
        # chunk_id = f"{source_document_id}_chunk_{idx}" if source_document_id else str(idx)

        # We need to map these back to OUR chunk IDs if they differ.
        # But for now let's just return what we got.

        entities_dicts = [e.model_dump() for e in entities]
        triples_dicts = [t.model_dump() for t in triples]

        # Patch source_chunk_ids to match input if needed?
        # The request.chunks has actual IDs.
        # The extractor generates IDs.
        # We can map by index.
        for i, chunk in enumerate(request.chunks):
            generated_chunk_id = f"{request.document_id}_chunk_{i}"
            # Find entities with this source_chunk_id and update it
            for e in entities_dicts:
                if e.get("source_chunk_id") == generated_chunk_id:
                    e["source_chunk_id"] = chunk.id
                    e["chunk_ids"] = [chunk.id]  # Add this for convenience

            for t in triples_dicts:
                if t.get("source_chunk_id") == generated_chunk_id:
                    t["source_chunk_id"] = chunk.id

        return EntityExtractionResponse(
            entities=entities_dicts, triples=triples_dicts, entity_count=len(entities)
        )
    except Exception as e:
        logger.exception(f"Entity extraction failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/build", response_model=BuildGraphResponse)
async def build_graph(request: BuildGraphRequest):
    """
    Build knowledge graph for an existing document.

    Expects the document and its chunks to already exist in Neo4j.
    Performs entity extraction, linking, and similarity analysis.
    """
    try:
        stats = await graph_builder.build_from_existing_document(document_id=request.document_id)

        return BuildGraphResponse(
            success=True,
            node_count=stats.get("node_count", 0),
            relationship_count=stats.get("relationship_count", 0),
            entity_count=stats.get("entity_count", 0),
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception(f"Graph building failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Color mapping for entity types
ENTITY_COLORS = {
    EntityType.PERSON: "#FF6B6B",
    EntityType.ORGANIZATION: "#4ECDC4",
    EntityType.LOCATION: "#45B7D1",
    EntityType.DATE: "#96CEB4",
    EntityType.EVENT: "#FFEAA7",
    EntityType.CONCEPT: "#DDA0DD",
    EntityType.PRODUCT: "#98D8C8",
    EntityType.TECHNOLOGY: "#F7DC6F",
    EntityType.DOCUMENT: "#85C1E9",
    EntityType.CHUNK: "#D7BDE2",
    EntityType.OTHER: "#AEB6BF",
}


@router.get("/document/{document_id}", response_model=GraphData)
async def get_document_graph(
    request: Request,
    document_id: str,
    user_id: Optional[str] = None,
    include_chunks: bool = Query(True, alias="includeChunks", description="Include chunk nodes"),
    include_entities: bool = Query(
        True, alias="includeEntities", description="Include entity nodes"
    ),
    max_nodes: int = Query(100, alias="maxNodes", description="Maximum nodes to return"),
):
    """
    Get the knowledge graph for a specific document.

    Returns nodes and links for visualization in react-force-graph.
    """
    try:
        nodes = []
        links = []

        # Get document
        document = await neo4j_client.get_document(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        effective_user_id = _resolve_effective_user_id(request, user_id)
        if effective_user_id and document.user_id and document.user_id != effective_user_id:
            raise HTTPException(status_code=404, detail="Document not found")

        # Add document node
        nodes.append(
            GraphNode(
                id=document.id,
                label=document.filename,
                type="document",
                size=2.0,
                color=ENTITY_COLORS[EntityType.DOCUMENT],
                metadata={
                    "file_type": document.file_type,
                    "chunk_count": document.chunk_count,
                    "entity_count": document.entity_count,
                    "title": document.title,
                    "author": document.author,
                },
            )
        )

        # Get chunks and entities
        query = """
        MATCH (d:SourceDocument {id: $document_id})-[:HAS_CHUNK]->(c:ContentChunk)
        OPTIONAL MATCH (c)-[:MENTIONS]->(e:Entity)
        RETURN c, collect(DISTINCT e) as entities
        LIMIT $limit
        """

        async with neo4j_client.session() as session:
            result = await session.run(query, document_id=document_id, limit=max_nodes)

            seen_entities = set()

            async for record in result:
                chunk = record["c"]
                entities = record["entities"]

                if include_chunks:
                    chunk_id = chunk["id"]
                    nodes.append(
                        GraphNode(
                            id=chunk_id,
                            label=f"Chunk {chunk.get('chunk_index', 0) + 1}",
                            type="chunk",
                            size=0.5,
                            color=ENTITY_COLORS[EntityType.CHUNK],
                            metadata={
                                "page": chunk.get("page_number"),
                                "content": chunk.get("content", ""),
                                "chunk_index": chunk.get("chunk_index"),
                                "char_count": chunk.get("char_count"),
                                "word_count": chunk.get("word_count"),
                            },
                        )
                    )

                    # Link chunk to document
                    links.append(
                        GraphLink(
                            source=document_id, target=chunk_id, label="HAS_CHUNK", weight=0.5
                        )
                    )

                    if include_entities:
                        for entity in entities:
                            if entity and entity["id"] not in seen_entities:
                                seen_entities.add(entity["id"])

                                entity_type = EntityType(entity.get("entity_type", "OTHER"))
                                nodes.append(
                                    GraphNode(
                                        id=entity["id"],
                                        label=entity["name"],
                                        type=entity.get("entity_type", "OTHER"),
                                        size=1.0,
                                        color=ENTITY_COLORS.get(
                                            entity_type, ENTITY_COLORS[EntityType.OTHER]
                                        ),
                                        metadata={
                                            "description": entity.get("description"),
                                            "aliases": entity.get("aliases"),
                                            "confidence": entity.get("confidence"),
                                        },
                                    )
                                )

                            if entity:
                                links.append(
                                    GraphLink(
                                        source=chunk_id,
                                        target=entity["id"],
                                        label="MENTIONS",
                                        weight=0.3,
                                    )
                                )

        # Get entity relationships
        if include_entities and seen_entities:
            rel_query = """
            MATCH (e1:Entity)-[r]->(e2:Entity)
            WHERE e1.id IN $entity_ids AND e2.id IN $entity_ids
            RETURN e1.id as source, e2.id as target, type(r) as rel_type
            """

            async with neo4j_client.session() as session:
                rel_result = await session.run(rel_query, entity_ids=list(seen_entities))

                async for record in rel_result:
                    links.append(
                        GraphLink(
                            source=record["source"],
                            target=record["target"],
                            label=record["rel_type"],
                            weight=0.8,
                        )
                    )

        return GraphData(
            nodes=nodes,
            links=links,
            stats={
                "node_count": len(nodes),
                "link_count": len(links),
                "chunk_count": sum(1 for n in nodes if n.type == "chunk"),
                "entity_count": len(seen_entities),
            },
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Graph query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/entity/{entity_id}", response_model=GraphData)
async def get_entity_graph(
    entity_id: str,
    depth: int = Query(2, ge=1, le=4, description="Traversal depth"),
    max_nodes: int = Query(50, alias="maxNodes", description="Maximum nodes"),
):
    """
    Get the graph centered on a specific entity.

    Shows the entity and its related entities up to specified depth.
    """
    try:
        # Validate depth parameter to prevent injection
        if not isinstance(depth, int) or depth < 1 or depth > 4:
            raise HTTPException(status_code=400, detail="Invalid depth parameter")

        # Use parameterized query - depth is validated as int so safe to use in range
        query = f"""
        MATCH path = (start:Entity {{id: $entity_id}})-[*1..{depth}]-(related)
        WHERE related:Entity OR related:ContentChunk
        WITH start, related, relationships(path) as rels
        LIMIT $limit
        RETURN DISTINCT start, related, rels
        """

        nodes = []
        links = []
        seen_nodes = set()

        async with neo4j_client.session() as session:
            result = await session.run(query, entity_id=entity_id, limit=max_nodes)

            async for record in result:
                start = record["start"]
                related = record["related"]

                # Add start node
                if start["id"] not in seen_nodes:
                    seen_nodes.add(start["id"])
                    entity_type = EntityType(start.get("entity_type", "OTHER"))
                    nodes.append(
                        GraphNode(
                            id=start["id"],
                            label=start["name"],
                            type=start.get("entity_type", "OTHER"),
                            size=1.5,
                            color=ENTITY_COLORS.get(entity_type, ENTITY_COLORS[EntityType.OTHER]),
                            metadata={
                                "description": start.get("description"),
                                "aliases": start.get("aliases"),
                                "confidence": start.get("confidence"),
                            },
                        )
                    )

                # Add related node
                if related["id"] not in seen_nodes:
                    seen_nodes.add(related["id"])

                    if "name" in related:  # Entity
                        entity_type = EntityType(related.get("entity_type", "OTHER"))
                        nodes.append(
                            GraphNode(
                                id=related["id"],
                                label=related["name"],
                                type=related.get("entity_type", "OTHER"),
                                size=1.0,
                                color=ENTITY_COLORS.get(
                                    entity_type, ENTITY_COLORS[EntityType.OTHER]
                                ),
                                metadata={
                                    "description": related.get("description"),
                                    "aliases": related.get("aliases"),
                                    "confidence": related.get("confidence"),
                                },
                            )
                        )
                    else:  # Chunk
                        nodes.append(
                            GraphNode(
                                id=related["id"],
                                label="Chunk",
                                type="chunk",
                                size=0.5,
                                color=ENTITY_COLORS[EntityType.CHUNK],
                                metadata={
                                    "content": related.get("content", ""),
                                    "page": related.get("page_number"),
                                    "chunk_index": related.get("chunk_index"),
                                    "char_count": related.get("char_count"),
                                    "word_count": related.get("word_count"),
                                },
                            )
                        )

        # Get relationships between found nodes
        if len(seen_nodes) > 1:
            rel_query = """
            MATCH (a)-[r]->(b)
            WHERE a.id IN $node_ids AND b.id IN $node_ids
            RETURN a.id as source, b.id as target, type(r) as rel_type
            """

            async with neo4j_client.session() as session:
                rel_result = await session.run(rel_query, node_ids=list(seen_nodes))

                async for record in rel_result:
                    links.append(
                        GraphLink(
                            source=record["source"],
                            target=record["target"],
                            label=record["rel_type"],
                        )
                    )

        return GraphData(
            nodes=nodes,
            links=links,
            stats={"node_count": len(nodes), "link_count": len(links), "depth": depth},
        )

    except Exception as e:
        logger.exception(f"Entity graph query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/search", response_model=GraphData)
async def search_graph(
    query: str = Query(..., description="Search query"),
    entity_types: Optional[List[str]] = Query(
        None, alias="entityTypes", description="Filter by entity types"
    ),
    max_nodes: int = Query(30, alias="maxNodes", description="Maximum nodes"),
):
    """
    Search for entities and return as graph data.

    Useful for finding and visualizing specific entities.
    """
    try:
        # Build query with parameterized entity types
        search_query = """
        CALL db.index.fulltext.queryNodes('entity_search', $search_term)
        YIELD node as e, score
        WHERE score > 0.5
        """

        # Add entity type filter if provided - use parameterized query
        query_params = {"search_term": query, "limit": max_nodes}
        if entity_types:
            search_query += " AND e.entity_type IN $entity_types"
            query_params["entity_types"] = entity_types

        search_query += """
        WITH e, score
        ORDER BY score DESC
        LIMIT $limit
        OPTIONAL MATCH (e)-[r]-(related:Entity)
        RETURN e, score, collect(DISTINCT {entity: related, rel: type(r)}) as connections
        """

        nodes = []
        links = []
        seen_nodes = set()

        async with neo4j_client.session() as session:
            result = await session.run(search_query, **query_params)

            async for record in result:
                entity = record["e"]
                score = record["score"]
                connections = record["connections"]

                if entity["id"] not in seen_nodes:
                    seen_nodes.add(entity["id"])
                    entity_type = EntityType(entity.get("entity_type", "OTHER"))

                    nodes.append(
                        GraphNode(
                            id=entity["id"],
                            label=entity["name"],
                            type=entity.get("entity_type", "OTHER"),
                            size=0.5 + score,  # Size based on relevance
                            color=ENTITY_COLORS.get(entity_type, ENTITY_COLORS[EntityType.OTHER]),
                            metadata={
                                "score": score,
                                "description": entity.get("description"),
                                "aliases": entity.get("aliases"),
                                "confidence": entity.get("confidence"),
                            },
                        )
                    )

                for conn in connections:
                    related = conn.get("entity")
                    rel_type = conn.get("rel")

                    if related and related["id"] not in seen_nodes:
                        seen_nodes.add(related["id"])
                        related_type = EntityType(related.get("entity_type", "OTHER"))

                        nodes.append(
                            GraphNode(
                                id=related["id"],
                                label=related["name"],
                                type=related.get("entity_type", "OTHER"),
                                size=0.8,
                                color=ENTITY_COLORS.get(
                                    related_type, ENTITY_COLORS[EntityType.OTHER]
                                ),
                                metadata={
                                    "description": related.get("description"),
                                    "aliases": related.get("aliases"),
                                    "confidence": related.get("confidence"),
                                },
                            )
                        )

                    if related:
                        links.append(
                            GraphLink(
                                source=entity["id"],
                                target=related["id"],
                                label=rel_type or "RELATED",
                            )
                        )

        return GraphData(
            nodes=nodes,
            links=links,
            stats={"query": query, "node_count": len(nodes), "link_count": len(links)},
        )

    except Exception as e:
        logger.exception(f"Graph search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def get_graph_stats() -> dict[str, Any]:
    """
    Get overall knowledge graph statistics.
    """
    try:
        stats = {}

        # Count nodes by type
        count_query = """
        MATCH (n)
        RETURN labels(n)[0] as label, count(n) as count
        """

        async with neo4j_client.session() as session:
            result = await session.run(count_query)
            node_counts = {}
            async for record in result:
                node_counts[record["label"]] = record["count"]
            stats["node_counts"] = node_counts

            # Count relationships
            rel_query = """
            MATCH ()-[r]->()
            RETURN type(r) as type, count(r) as count
            """
            result = await session.run(rel_query)
            rel_counts = {}
            async for record in result:
                rel_counts[record["type"]] = record["count"]
            stats["relationship_counts"] = rel_counts

            # Total counts
            stats["total_nodes"] = sum(node_counts.values())
            stats["total_relationships"] = sum(rel_counts.values())

        return stats

    except Exception as e:
        logger.exception(f"Stats query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/full", response_model=GraphData)
async def get_full_graph(
    max_nodes: int = Query(
        200, alias="maxNodes", ge=10, le=500, description="Maximum nodes to return"
    ),
    include_chunks: bool = Query(False, alias="includeChunks", description="Include chunk nodes"),
):
    """
    Get the full knowledge graph for visualization.

    Returns all entities and their relationships up to max_nodes limit.
    Primarily used for the graph explorer/insights page.
    """
    try:
        nodes = []
        links = []
        seen_nodes = set()

        # Get all entities with their relationships
        if include_chunks:
            query = """
            MATCH (n)
            WHERE n:Entity OR n:SourceDocument OR n:ContentChunk
            WITH n
            LIMIT $limit
            OPTIONAL MATCH (n)-[r]-(m)
            WHERE m:Entity OR m:SourceDocument OR m:ContentChunk
            RETURN n, collect(DISTINCT {rel: type(r), target: m}) as connections
            """
        else:
            query = """
            MATCH (n)
            WHERE n:Entity OR n:SourceDocument
            WITH n
            LIMIT $limit
            OPTIONAL MATCH (n)-[r]-(m)
            WHERE m:Entity OR m:SourceDocument
            RETURN n, collect(DISTINCT {rel: type(r), target: m}) as connections
            """

        async with neo4j_client.session() as session:
            result = await session.run(query, limit=max_nodes)

            async for record in result:
                node = record["n"]
                connections = record["connections"]

                node_id = node.get("id")
                if not node_id or node_id in seen_nodes:
                    continue

                seen_nodes.add(node_id)

                # Determine node type and properties
                labels = list(node.labels) if hasattr(node, "labels") else []

                if "Entity" in labels:
                    entity_type = node.get("entity_type", "OTHER")
                    nodes.append(
                        GraphNode(
                            id=node_id,
                            label=node.get("name", "Unknown"),
                            type=entity_type,
                            size=1.0,
                            color=ENTITY_COLORS.get(
                                EntityType(entity_type)
                                if entity_type in [e.value for e in EntityType]
                                else EntityType.OTHER,
                                ENTITY_COLORS[EntityType.OTHER],
                            ),
                            metadata={
                                "description": node.get("description"),
                                "aliases": node.get("aliases"),
                                "confidence": node.get("confidence"),
                            },
                        )
                    )
                elif "SourceDocument" in labels:
                    nodes.append(
                        GraphNode(
                            id=node_id,
                            label=node.get("filename", "Document"),
                            type="document",
                            size=2.0,
                            color=ENTITY_COLORS[EntityType.DOCUMENT],
                            metadata={
                                "file_type": node.get("file_type"),
                                "title": node.get("title"),
                                "author": node.get("author"),
                                "chunk_count": node.get("chunk_count"),
                                "entity_count": node.get("entity_count"),
                            },
                        )
                    )
                elif "ContentChunk" in labels and include_chunks:
                    nodes.append(
                        GraphNode(
                            id=node_id,
                            label=f"Chunk {node.get('chunk_index', 0) + 1}",
                            type="chunk",
                            size=0.5,
                            color=ENTITY_COLORS[EntityType.CHUNK],
                            metadata={
                                "page": node.get("page_number"),
                                "content": node.get("content", ""),
                                "chunk_index": node.get("chunk_index"),
                                "char_count": node.get("char_count"),
                                "word_count": node.get("word_count"),
                            },
                        )
                    )

                # Process connections
                for conn in connections:
                    rel_type = conn.get("rel")
                    target = conn.get("target")

                    if target and rel_type:
                        target_id = target.get("id")
                        if target_id:
                            # Add link (will handle duplicates later)
                            links.append(
                                GraphLink(
                                    source=node_id,
                                    target=target_id,
                                    label=rel_type,
                                    weight=0.5,
                                )
                            )

        # Deduplicate links and only keep links between existing nodes
        unique_links = {}
        for link in links:
            if link.source in seen_nodes and link.target in seen_nodes:
                key = f"{link.source}-{link.target}-{link.label}"
                if key not in unique_links:
                    unique_links[key] = link

        return GraphData(
            nodes=nodes,
            links=list(unique_links.values()),
            stats={
                "node_count": len(nodes),
                "link_count": len(unique_links),
                "entity_count": sum(1 for n in nodes if n.type not in ["document", "chunk"]),
                "document_count": sum(1 for n in nodes if n.type == "document"),
            },
        )

    except Exception as e:
        logger.exception(f"Full graph query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class EntityRelationship(BaseModel):
    """Entity-to-entity relationship for visualization."""

    model_config = ConfigDict(populate_by_name=True)

    source_id: str = Field(..., alias="sourceId")
    source_name: str = Field(..., alias="sourceName")
    source_type: str = Field(..., alias="sourceType")
    relation_type: str = Field(..., alias="relationType")
    description: Optional[str] = None
    confidence: float = 1.0
    target_id: str = Field(..., alias="targetId")
    target_name: str = Field(..., alias="targetName")
    target_type: str = Field(..., alias="targetType")


class EntityRelationshipsResponse(BaseModel):
    """Response containing entity relationships."""

    model_config = ConfigDict(populate_by_name=True)

    relationships: List[EntityRelationship]
    total_count: int = Field(..., alias="totalCount")


@router.get("/document/{document_id}/relationships", response_model=EntityRelationshipsResponse)
async def get_document_entity_relationships(
    document_id: str,
    relation_types: Optional[List[str]] = Query(
        None, alias="relationTypes", description="Filter by relationship types"
    ),
    limit: int = Query(100, ge=1, le=500, description="Maximum relationships to return"),
):
    """
    Get entity-to-entity relationships for a document.

    Returns relationships between entities extracted from the document,
    useful for understanding connections and building knowledge graphs.
    """
    try:
        relationships_data = await neo4j_client.get_entity_relationships(
            document_id=document_id,
            relation_types=relation_types,
            limit=limit,
        )

        relationships = [
            EntityRelationship(
                source_id=r["source_id"],
                source_name=r["source_name"],
                source_type=r["source_type"],
                relation_type=r["relation_type"],
                description=r.get("description"),
                confidence=r.get("confidence", 1.0),
                target_id=r["target_id"],
                target_name=r["target_name"],
                target_type=r["target_type"],
            )
            for r in relationships_data
        ]

        return EntityRelationshipsResponse(
            relationships=relationships,
            total_count=len(relationships),
        )

    except Exception as e:
        logger.exception(f"Failed to get entity relationships: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/document/{document_id}/visualization")
async def get_document_visualization(
    document_id: str,
    include_chunks: bool = Query(False, alias="includeChunks", description="Include chunk nodes"),
    max_entities: int = Query(
        100, alias="maxEntities", ge=10, le=500, description="Maximum entities"
    ),
):
    """
    Get optimized graph visualization data for a document.

    Returns nodes and edges in a format suitable for react-force-graph
    or similar visualization libraries. Includes entity-to-entity relationships.
    """
    try:
        graph_data = await neo4j_client.get_document_graph(
            document_id=document_id,
            include_chunks=include_chunks,
            max_entities=max_entities,
        )

        return graph_data

    except Exception as e:
        logger.exception(f"Failed to get document visualization: {e}")
        raise HTTPException(status_code=500, detail=str(e))
