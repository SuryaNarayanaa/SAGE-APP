"""
Entity extractor using LLM for named entity recognition.
Extracts entities and relationships from text chunks.
"""

import asyncio
from typing import Optional
import logging
import json
import re
import hashlib

import ollama

from ..config.settings import settings
from .models import Entity, Triple, EntityType, RelationType


logger = logging.getLogger(__name__)


# Prompt for entity extraction
ENTITY_EXTRACTION_PROMPT = """Extract all named entities and their relationships from the following text.

For each entity, identify:
- Name: The entity's name or label
- Type: One of PERSON, ORGANIZATION, LOCATION, DATE, EVENT, CONCEPT, PRODUCT, TECHNOLOGY, OTHER

For each relationship, identify:
- Subject: The source entity name
- Predicate: The relationship type (e.g., "works for", "located in", "created by")
- Object: The target entity name

Return your response as a JSON object with this exact structure:
{
  "entities": [
    {"name": "entity name", "type": "ENTITY_TYPE", "description": "brief description"}
  ],
  "relationships": [
    {"subject": "entity1", "predicate": "relationship", "object": "entity2"}
  ]
}

Text to analyze:
---
{text}
---

JSON Response:"""


class EntityExtractor:
    """
    Extracts entities and relationships from text using LLM.
    Uses Ollama for local LLM inference.
    """

    def __init__(self, model: str = None, host: str = None, max_retries: int = 3):
        """
        Initialize entity extractor.

        Args:
            model: Ollama model name
            host: Ollama server host
            max_retries: Maximum retry attempts
        """
        self.model = model or settings.ollama_model
        self.host = host or settings.ollama_host
        self.max_retries = max_retries
        self._client = None

    @property
    def client(self):
        """Get Ollama client."""
        if self._client is None:
            self._client = ollama.AsyncClient(host=self.host)
        return self._client

    def _generate_entity_id(self, name: str, entity_type: str) -> str:
        """Generate a unique ID for an entity."""
        combined = f"{name.lower().strip()}:{entity_type}"
        return hashlib.md5(combined.encode()).hexdigest()[:16]

    def _parse_entity_type(self, type_str: str) -> EntityType:
        """Parse entity type string to enum."""
        try:
            return EntityType(type_str.upper())
        except ValueError:
            return EntityType.OTHER

    async def extract_entities(
        self,
        text: str,
        source_document_id: Optional[str] = None,
        source_chunk_id: Optional[str] = None,
    ) -> tuple[list[Entity], list[Triple]]:
        """
        Extract entities and relationships from text.

        Args:
            text: Text to analyze
            source_document_id: Source document ID
            source_chunk_id: Source chunk ID

        Returns:
            Tuple of (entities, triples)
        """
        if not text or len(text.strip()) < 20:
            return [], []

        prompt = ENTITY_EXTRACTION_PROMPT.format(text=text[:4000])  # Limit text length

        for attempt in range(self.max_retries):
            try:
                response = await self.client.chat(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    options={"temperature": 0.1},
                )

                content = response["message"]["content"]

                # Parse JSON response
                entities, triples = self._parse_response(
                    content, source_document_id, source_chunk_id
                )

                return entities, triples

            except json.JSONDecodeError as e:
                logger.warning(
                    f"Failed to parse LLM response (attempt {attempt + 1}): {e}"
                )
                if attempt == self.max_retries - 1:
                    return [], []
            except Exception as e:
                logger.error(f"Entity extraction failed (attempt {attempt + 1}): {e}")
                if attempt == self.max_retries - 1:
                    return [], []
                await asyncio.sleep(1)

        return [], []

    def _parse_response(
        self,
        content: str,
        source_document_id: Optional[str],
        source_chunk_id: Optional[str],
    ) -> tuple[list[Entity], list[Triple]]:
        """Parse LLM response into entities and triples."""
        # Try to extract JSON from response
        json_match = re.search(r"\{[\s\S]*\}", content)
        if not json_match:
            logger.warning("No JSON found in LLM response")
            return [], []

        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError:
            logger.warning("Invalid JSON in LLM response")
            return [], []

        # Parse entities
        entities = []
        entity_name_to_id = {}  # For relationship mapping

        for ent_data in data.get("entities", []):
            name = ent_data.get("name", "").strip()
            if not name:
                continue

            entity_type = self._parse_entity_type(ent_data.get("type", "OTHER"))
            entity_id = self._generate_entity_id(name, entity_type.value)
            entity_name_to_id[name.lower()] = entity_id

            entity = Entity(
                id=entity_id,
                name=name,
                entity_type=entity_type,
                description=ent_data.get("description"),
                source_document_id=source_document_id,
                source_chunk_id=source_chunk_id,
            )
            entities.append(entity)

        # Parse relationships as triples
        triples = []
        for rel_data in data.get("relationships", []):
            subject = rel_data.get("subject", "").strip()
            predicate = rel_data.get("predicate", "").strip()
            obj = rel_data.get("object", "").strip()

            if not all([subject, predicate, obj]):
                continue

            # Determine subject and object types
            subject_type = EntityType.OTHER
            object_type = EntityType.OTHER

            for ent in entities:
                if ent.name.lower() == subject.lower():
                    subject_type = ent.entity_type
                if ent.name.lower() == obj.lower():
                    object_type = ent.entity_type

            triple = Triple(
                subject=subject,
                subject_type=subject_type,
                predicate=predicate,
                object=obj,
                object_type=object_type,
                source_chunk_id=source_chunk_id,
            )
            triples.append(triple)

        return entities, triples

    async def extract_entities_batch(
        self,
        texts: list[str],
        source_document_id: Optional[str] = None,
        max_concurrent: int = 3,
    ) -> tuple[list[Entity], list[Triple]]:
        """
        Extract entities from multiple texts.

        Args:
            texts: List of texts to analyze
            source_document_id: Source document ID
            max_concurrent: Maximum concurrent extractions

        Returns:
            Combined entities and triples
        """
        semaphore = asyncio.Semaphore(max_concurrent)

        async def extract_with_limit(idx: int, text: str):
            async with semaphore:
                chunk_id = (
                    f"{source_document_id}_{idx}" if source_document_id else str(idx)
                )
                return await self.extract_entities(text, source_document_id, chunk_id)

        tasks = [extract_with_limit(idx, text) for idx, text in enumerate(texts)]

        results = await asyncio.gather(*tasks)

        # Combine results
        all_entities = []
        all_triples = []
        seen_entity_ids = set()

        for entities, triples in results:
            for entity in entities:
                if entity.id not in seen_entity_ids:
                    all_entities.append(entity)
                    seen_entity_ids.add(entity.id)
            all_triples.extend(triples)

        return all_entities, all_triples


# Default instance
entity_extractor = EntityExtractor()
