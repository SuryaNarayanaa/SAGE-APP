"""
Pydantic models for knowledge graph entities and relationships.
Defines the structure for nodes and edges in Neo4j.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class EntityType(str, Enum):
    """Types of entities that can be extracted."""

    PERSON = "PERSON"
    ORGANIZATION = "ORGANIZATION"
    LOCATION = "LOCATION"
    DATE = "DATE"
    EVENT = "EVENT"
    CONCEPT = "CONCEPT"
    PRODUCT = "PRODUCT"
    TECHNOLOGY = "TECHNOLOGY"
    DOCUMENT = "DOCUMENT"
    CHUNK = "CHUNK"
    OTHER = "OTHER"


class RelationType(str, Enum):
    """Types of relationships between entities."""

    MENTIONS = "MENTIONS"
    RELATED_TO = "RELATED_TO"
    PART_OF = "PART_OF"
    WORKS_FOR = "WORKS_FOR"
    LOCATED_IN = "LOCATED_IN"
    OCCURRED_ON = "OCCURRED_ON"
    CREATED_BY = "CREATED_BY"
    REFERS_TO = "REFERS_TO"
    HAS_CHUNK = "HAS_CHUNK"
    SIMILAR_TO = "SIMILAR_TO"


class Entity(BaseModel):
    """Represents an entity node in the knowledge graph."""

    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., description="Unique entity identifier")
    name: str = Field(..., description="Entity name/label")
    entity_type: EntityType = Field(..., alias="type", description="Type of entity")

    # Optional metadata
    description: Optional[str] = None
    aliases: list[str] = Field(default_factory=list)
    properties: dict[str, Any] = Field(default_factory=dict)

    # Source tracking
    source_document_id: Optional[str] = None
    source_chunk_id: Optional[str] = None
    confidence: float = Field(default=1.0, ge=0, le=1)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    @field_validator("entity_type", mode="before")
    @classmethod
    def coerce_entity_type(cls, value: EntityType | str) -> EntityType:
        """Coerce unknown legacy entity labels to OTHER."""
        if isinstance(value, EntityType):
            return value
        try:
            return EntityType(value)
        except ValueError:
            return EntityType.OTHER

    @property
    def type(self) -> EntityType:
        """Legacy compatibility alias."""
        return self.entity_type


class Relationship(BaseModel):
    """Represents a relationship edge in the knowledge graph."""

    model_config = ConfigDict(populate_by_name=True)

    source_id: str = Field(..., alias="source", description="Source entity ID")
    target_id: str = Field(..., alias="target", description="Target entity ID")
    relation_type: RelationType = Field(..., alias="type", description="Type of relationship")

    # Optional metadata
    description: Optional[str] = None
    properties: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=1.0, ge=0, le=1)

    # Source tracking
    source_chunk_id: Optional[str] = None

    @property
    def source(self) -> str:
        """Legacy compatibility alias."""
        return self.source_id

    @property
    def target(self) -> str:
        """Legacy compatibility alias."""
        return self.target_id

    @property
    def type(self) -> RelationType:
        """Legacy compatibility alias."""
        return self.relation_type


class ContentChunk(BaseModel):
    """Represents a content chunk node in the knowledge graph."""

    id: str = Field(..., description="Unique chunk identifier")
    content: str = Field(..., description="Text content")
    embedding: list[float] = Field(default_factory=list, description="Vector embedding")

    # Location information
    page_number: Optional[int] = None
    timestamp_start: Optional[float] = None
    timestamp_end: Optional[float] = None
    chunk_index: int = 0

    # Source document reference
    document_id: str = Field(..., description="Parent document ID")
    convex_chunk_id: Optional[str] = None  # Reference to Convex

    # Metadata
    char_count: int = 0
    word_count: int = 0
    embedding_provider: Optional[str] = None
    embedding_model: Optional[str] = None
    embedding_dimensions: Optional[int] = None
    embedding_version: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)


class SourceDocument(BaseModel):
    """Represents a source document node in the knowledge graph."""

    id: str = Field(..., description="Unique document identifier")
    filename: str = Field(..., description="Original filename")
    file_type: str = Field(..., description="File type/extension")

    # Convex reference
    convex_document_id: Optional[str] = None
    convex_storage_id: Optional[str] = None
    user_id: Optional[str] = None

    # Metadata
    title: Optional[str] = None
    author: Optional[str] = None
    description: Optional[str] = None
    page_count: Optional[int] = None
    duration: Optional[float] = None  # For audio/video
    url: Optional[str] = None  # For web sources

    # Processing status
    status: str = "pending"
    chunk_count: int = 0
    entity_count: int = 0

    # Timestamps
    created_at: Optional[datetime] = Field(default_factory=datetime.now)
    processed_at: Optional[datetime] = None

    model_config = {
        "arbitrary_types_allowed": True,
    }

    @field_serializer("created_at", "processed_at")
    @classmethod
    def serialize_datetime(cls, v: Optional[datetime]) -> Optional[str]:
        """Serialize datetime fields to ISO format."""
        return v.isoformat() if v else None


class Triple(BaseModel):
    """Represents a subject-predicate-object triple for knowledge extraction."""

    subject: str = Field(..., description="Subject entity")
    subject_type: EntityType = Field(default=EntityType.OTHER)
    predicate: str = Field(..., description="Relationship/action")
    object: str = Field(..., description="Object entity")
    object_type: EntityType = Field(default=EntityType.OTHER)
    confidence: float = Field(default=1.0, ge=0, le=1)
    source_chunk_id: Optional[str] = None


class GraphQueryResult(BaseModel):
    """Result from a graph query."""

    nodes: list[Entity] = Field(default_factory=list)
    relationships: list[Relationship] = Field(default_factory=list)
    chunks: list[ContentChunk] = Field(default_factory=list)
    query_time_ms: float = 0
