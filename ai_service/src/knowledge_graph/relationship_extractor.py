"""
Relationship extractor using LLM for entity relationship extraction.
Extracts semantic relationships between entities mentioned in text.
Uses unified LLM client with automatic provider failover.
"""

import asyncio
import hashlib
import json
import logging
import re

from ..config.settings import settings
from ..generation.llm_client import LLMClient, llm_client
from .models import Entity, Relationship, RelationType

logger = logging.getLogger(__name__)


# Prompt for relationship extraction between known entities
RELATIONSHIP_EXTRACTION_PROMPT = """Extract relationships between the given entities based on the text.

For each relationship found, identify:
- subject: The source entity name (must be from the list below)
- relation: The type of relationship (WORKS_FOR, LOCATED_IN, PART_OF, CREATED_BY,
  FOUNDED, CEO_OF, ACQUIRED_BY, PARTNER_OF, INVESTED_IN, COMPETES_WITH, RELATED_TO, etc.)
- object: The target entity name (must be from the list below)
- confidence: How confident you are (0.0 to 1.0)
- evidence: Brief quote from text supporting this relationship

Known entities:
{entities}

Text to analyze:
---
{text}
---

Return ONLY a JSON array of relationships. If no clear relationships exist, return an empty array.
Only include relationships where BOTH subject and object are from the known entities list above.

Example format:
[
  {{"subject": "John Smith", "relation": "WORKS_FOR", "object": "Acme Corp", "confidence": 0.95, "evidence": "John Smith, CEO of Acme Corp"}},
  {{"subject": "Acme Corp", "relation": "LOCATED_IN", "object": "New York", "confidence": 0.9, "evidence": "headquartered in New York"}}
]

Relationships:"""


# Prompt for cross-document relationship discovery
CROSS_ENTITY_RELATIONSHIP_PROMPT = """Analyze these entities and determine if relationships exist between them.
Consider semantic relationships like ownership, location, affiliation, causation, etc.

Entities:
{entities}

Context information for each entity:
{entity_contexts}

Return a JSON array of discovered relationships:
[
  {{"subject": "entity1_name", "relation": "RELATION_TYPE", "object": "entity2_name", "confidence": 0.0-1.0, "reasoning": "explanation"}}
]

Only include relationships with confidence >= 0.7.
Return empty array [] if no confident relationships found.

Relationships:"""


class RelationshipExtractor:
    """
    Extracts relationships between entities using LLM.

    Provides methods for:
    1. Extracting relationships from text given known entities
    2. Discovering relationships between entities across documents
    3. Enriching existing entity-entity connections

    Attributes:
        llm: LLM client for inference.
        max_retries: Maximum retry attempts for LLM calls.
        min_confidence: Minimum confidence threshold for relationships.

    Example:
        >>> extractor = RelationshipExtractor()
        >>> entities = [Entity(name="John"), Entity(name="Acme Corp")]
        >>> relationships = await extractor.extract_relationships(
        ...     text="John works for Acme Corp",
        ...     entities=entities
        ... )
        >>> print(relationships[0].relation_type)
        RelationType.WORKS_FOR
    """

    def __init__(
        self,
        llm: LLMClient | None = None,
        max_retries: int = 3,
        min_confidence: float | None = None,
    ) -> None:
        """
        Initialize relationship extractor.

        Args:
            llm: LLM client instance (uses default if not provided).
            max_retries: Maximum retry attempts for LLM calls.
            min_confidence: Minimum confidence for relationships.
                Defaults to settings.entity_confidence_threshold.
        """
        self.llm = llm or llm_client
        self.max_retries = max_retries
        self.min_confidence = (
            min_confidence if min_confidence is not None else settings.entity_confidence_threshold
        )

    def _generate_relationship_id(self, source_id: str, target_id: str, relation: str) -> str:
        """Generate a unique ID for a relationship."""
        combined = f"{source_id}:{relation}:{target_id}"
        return hashlib.md5(combined.encode()).hexdigest()[:16]

    def _map_relation_to_type(self, relation: str) -> RelationType:
        """Map a relation string to RelationType enum."""
        relation_lower = relation.lower().strip()

        mappings = {
            # Employment
            "works_for": RelationType.WORKS_FOR,
            "works for": RelationType.WORKS_FOR,
            "employed_by": RelationType.WORKS_FOR,
            "employed by": RelationType.WORKS_FOR,
            "employee_of": RelationType.WORKS_FOR,
            "ceo_of": RelationType.WORKS_FOR,
            "founder_of": RelationType.CREATED_BY,
            "founded": RelationType.CREATED_BY,
            "founded_by": RelationType.CREATED_BY,
            # Location
            "located_in": RelationType.LOCATED_IN,
            "located in": RelationType.LOCATED_IN,
            "based_in": RelationType.LOCATED_IN,
            "based in": RelationType.LOCATED_IN,
            "headquartered_in": RelationType.LOCATED_IN,
            "headquarters_in": RelationType.LOCATED_IN,
            # Hierarchy/Structure
            "part_of": RelationType.PART_OF,
            "part of": RelationType.PART_OF,
            "belongs_to": RelationType.PART_OF,
            "subsidiary_of": RelationType.PART_OF,
            "division_of": RelationType.PART_OF,
            "member_of": RelationType.PART_OF,
            # Creation
            "created_by": RelationType.CREATED_BY,
            "created by": RelationType.CREATED_BY,
            "authored_by": RelationType.CREATED_BY,
            "developed_by": RelationType.CREATED_BY,
            "invented_by": RelationType.CREATED_BY,
            "designed_by": RelationType.CREATED_BY,
            # References
            "refers_to": RelationType.REFERS_TO,
            "mentions": RelationType.MENTIONS,
            "references": RelationType.REFERS_TO,
            # Time
            "occurred_on": RelationType.OCCURRED_ON,
            "happened_on": RelationType.OCCURRED_ON,
            "occurred on": RelationType.OCCURRED_ON,
            "happened on": RelationType.OCCURRED_ON,
            # Similarity
            "similar_to": RelationType.SIMILAR_TO,
            "similar to": RelationType.SIMILAR_TO,
        }

        # Direct match
        if relation_lower in mappings:
            return mappings[relation_lower]

        # Partial match
        for key, rel_type in mappings.items():
            if key in relation_lower or relation_lower in key:
                return rel_type

        return RelationType.RELATED_TO

    async def extract_relationships(
        self,
        text: str,
        entities: list[Entity],
        source_chunk_id: str | None = None,
    ) -> list[Relationship]:
        """
        Extract relationships between entities from text.

        Uses LLM to identify semantic relationships between the given
        entities based on the provided text context.

        Args:
            text: Text content to analyze.
            entities: List of entities to find relationships between.
            source_chunk_id: Source chunk ID for provenance tracking.

        Returns:
            List of Relationship objects with confidence scores.

        Raises:
            No exceptions raised; returns empty list on failure.

        Example:
            >>> entities = [
            ...     Entity(id="e1", name="Apple", entity_type=EntityType.ORGANIZATION),
            ...     Entity(id="e2", name="Tim Cook", entity_type=EntityType.PERSON),
            ... ]
            >>> relationships = await extractor.extract_relationships(
            ...     text="Tim Cook is the CEO of Apple Inc.",
            ...     entities=entities
            ... )
        """
        if not text or len(text.strip()) < 20 or len(entities) < 2:
            return []

        # Build entity list for prompt
        entity_list = "\n".join([f"- {e.name} ({e.entity_type.value})" for e in entities])

        # Build entity name to ID mapping
        name_to_entity: dict[str, Entity] = {}
        for entity in entities:
            name_to_entity[entity.name.lower()] = entity
            # Also add without common suffixes
            simple_name = (
                entity.name.lower()
                .replace(" inc", "")
                .replace(" corp", "")
                .replace(" llc", "")
                .strip()
            )
            if simple_name != entity.name.lower():
                name_to_entity[simple_name] = entity

        prompt = RELATIONSHIP_EXTRACTION_PROMPT.format(
            entities=entity_list,
            text=text[:4000],  # Limit text length
        )

        for attempt in range(self.max_retries):
            try:
                response = await self.llm.generate(
                    prompt=prompt,
                    temperature=0.1,
                    max_tokens=1024,
                )

                content = response.content
                logger.debug(f"Relationship extraction using {response.provider}/{response.model}")

                relationships = self._parse_relationship_response(
                    content=content,
                    name_to_entity=name_to_entity,
                    source_chunk_id=source_chunk_id,
                )

                return relationships

            except json.JSONDecodeError as e:
                logger.warning(
                    f"Failed to parse relationship response (attempt {attempt + 1}): {e}"
                )
                if attempt == self.max_retries - 1:
                    return []
            except Exception as e:
                logger.error(f"Relationship extraction failed (attempt {attempt + 1}): {e}")
                if attempt == self.max_retries - 1:
                    return []
                await asyncio.sleep(1)

        return []

    def _parse_relationship_response(
        self,
        content: str,
        name_to_entity: dict[str, Entity],
        source_chunk_id: str | None,
    ) -> list[Relationship]:
        """Parse LLM response into Relationship objects."""
        # Try to extract JSON from response
        json_match = re.search(r"\[[\s\S]*\]", content)
        if not json_match:
            logger.warning("No JSON array found in relationship response")
            return []

        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError:
            logger.warning("Invalid JSON in relationship response")
            return []

        relationships = []
        for rel_data in data:
            subject_name = rel_data.get("subject", "").strip()
            object_name = rel_data.get("object", "").strip()
            relation = rel_data.get("relation", "").strip()
            confidence = float(rel_data.get("confidence", 0.5))
            evidence = rel_data.get("evidence", "")

            if not all([subject_name, object_name, relation]):
                continue

            if confidence < self.min_confidence:
                continue

            # Find matching entities
            subject_entity = name_to_entity.get(subject_name.lower())
            object_entity = name_to_entity.get(object_name.lower())

            if not subject_entity or not object_entity:
                logger.debug(f"Entity not found for relationship: {subject_name} -> {object_name}")
                continue

            # Skip self-relationships
            if subject_entity.id == object_entity.id:
                continue

            relation_type = self._map_relation_to_type(relation)

            relationship = Relationship(
                source_id=subject_entity.id,
                target_id=object_entity.id,
                relation_type=relation_type,
                description=relation,
                confidence=confidence,
                source_chunk_id=source_chunk_id,
                properties={"evidence": evidence} if evidence else {},
            )
            relationships.append(relationship)

        return relationships

    async def extract_relationships_batch(
        self,
        texts: list[str],
        entities: list[Entity],
        source_document_id: str | None = None,
        max_concurrent: int = 3,
    ) -> list[Relationship]:
        """
        Extract relationships from multiple text chunks.

        Processes chunks in parallel with concurrency control.

        Args:
            texts: List of text chunks to analyze.
            entities: All entities from the document.
            source_document_id: Source document ID for chunk ID generation.
            max_concurrent: Maximum concurrent LLM calls.

        Returns:
            Combined list of relationships from all chunks.

        Example:
            >>> chunks = ["Text 1...", "Text 2..."]
            >>> relationships = await extractor.extract_relationships_batch(
            ...     texts=chunks,
            ...     entities=all_entities,
            ...     source_document_id="doc_123"
            ... )
        """
        if len(entities) < 2:
            return []

        semaphore = asyncio.Semaphore(max_concurrent)

        async def extract_with_limit(idx: int, text: str) -> list[Relationship]:
            async with semaphore:
                chunk_id = f"{source_document_id}_chunk_{idx}" if source_document_id else str(idx)
                return await self.extract_relationships(
                    text=text,
                    entities=entities,
                    source_chunk_id=chunk_id,
                )

        tasks = [extract_with_limit(idx, text) for idx, text in enumerate(texts)]
        results = await asyncio.gather(*tasks)

        # Combine and deduplicate relationships
        all_relationships: list[Relationship] = []
        seen_pairs: set[tuple[str, str, str]] = set()

        for chunk_relationships in results:
            for rel in chunk_relationships:
                key = (rel.source_id, rel.relation_type.value, rel.target_id)
                if key not in seen_pairs:
                    all_relationships.append(rel)
                    seen_pairs.add(key)
                else:
                    # Update confidence if we see the same relationship again
                    for existing in all_relationships:
                        if (
                            existing.source_id,
                            existing.relation_type.value,
                            existing.target_id,
                        ) == key:
                            # Boost confidence when relationship is confirmed in multiple chunks
                            existing.confidence = min(1.0, existing.confidence + 0.1)
                            break

        return all_relationships

    async def discover_cross_entity_relationships(
        self,
        entities: list[Entity],
        entity_contexts: dict[str, str] | None = None,
    ) -> list[Relationship]:
        """
        Discover relationships between entities using their descriptions/contexts.

        This method attempts to find relationships even when entities appear
        in different chunks or documents.

        Args:
            entities: List of entities to analyze.
            entity_contexts: Optional dict mapping entity ID to context text.

        Returns:
            List of discovered relationships.

        Example:
            >>> entities = [entity1, entity2, entity3]
            >>> contexts = {"e1": "Apple is a tech company", "e2": "Tim Cook leads Apple"}
            >>> relationships = await extractor.discover_cross_entity_relationships(
            ...     entities=entities,
            ...     entity_contexts=contexts
            ... )
        """
        if len(entities) < 2:
            return []

        # Build entity info
        entity_list = "\n".join(
            [
                f"- {e.name} (type: {e.entity_type.value}, description: {e.description or 'N/A'})"
                for e in entities[:20]  # Limit to 20 entities
            ]
        )

        # Build context info
        context_info = ""
        if entity_contexts:
            context_parts = []
            for entity in entities[:20]:
                if entity.id in entity_contexts:
                    context_parts.append(
                        f"Context for {entity.name}: {entity_contexts[entity.id][:200]}"
                    )
            context_info = "\n".join(context_parts) or "No additional context available."
        else:
            context_info = "No additional context available."

        # Build name to entity mapping
        name_to_entity: dict[str, Entity] = {}
        for entity in entities:
            name_to_entity[entity.name.lower()] = entity

        prompt = CROSS_ENTITY_RELATIONSHIP_PROMPT.format(
            entities=entity_list,
            entity_contexts=context_info,
        )

        try:
            response = await self.llm.generate(
                prompt=prompt,
                temperature=0.2,
                max_tokens=1024,
            )

            relationships = self._parse_relationship_response(
                content=response.content,
                name_to_entity=name_to_entity,
                source_chunk_id=None,
            )

            return relationships

        except Exception as e:
            logger.error(f"Cross-entity relationship discovery failed: {e}")
            return []


# Default instance
relationship_extractor = RelationshipExtractor()
