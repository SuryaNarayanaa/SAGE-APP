"""
Jina AI Embedding client for generating embeddings via API.
Uses Jina AI's free tier (10M tokens/month) for high-quality embeddings.
"""

import asyncio
from typing import Optional
import logging

import httpx

from ..config.settings import settings
from .chunking import Chunk


logger = logging.getLogger(__name__)


class JinaEmbeddingGenerator:
    """
    Generates embeddings using Jina AI's Embedding API.
    Free tier: 10M tokens/month with jina-embeddings-v3.
    
    API docs: https://jina.ai/embeddings/
    """

    BASE_URL = "https://api.jina.ai/v1"

    def __init__(
        self,
        api_key: str = None,
        model: str = None,
        dimensions: int = None,
        normalize: bool = True,
    ):
        """
        Initialize Jina embedding generator.

        Args:
            api_key: Jina AI API key (free tier available)
            model: Embedding model (default: jina-embeddings-v3)
            dimensions: Output dimensions (v3: up to 1024, v4: up to 2048)
            normalize: Whether to L2 normalize embeddings
        """
        self.api_key = api_key or settings.jina_api_key
        self.model = model or settings.jina_embedding_model
        self._dimensions = dimensions or settings.jina_embedding_dimensions
        self.normalize = normalize
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Get or create async HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=60.0,
            )
        return self._client

    async def close(self):
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    @property
    def dimensions(self) -> int:
        """Get embedding dimensions."""
        return self._dimensions

    async def embed_text(self, text: str) -> list[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            Embedding as list of floats
        """
        embeddings = await self.embed_texts([text])
        return embeddings[0] if embeddings else []

    async def embed_texts(
        self, texts: list[str], batch_size: int = 32
    ) -> list[list[float]]:
        """
        Generate embeddings for multiple texts.

        Args:
            texts: List of texts to embed
            batch_size: Batch size for API calls (Jina supports up to 2048 inputs)

        Returns:
            List of embeddings
        """
        if not texts:
            return []

        if not self.api_key:
            raise ValueError("Jina API key not configured. Set JINA_API_KEY env variable.")

        all_embeddings = []

        # Process in batches
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            
            try:
                response = await self.client.post(
                    "/embeddings",
                    json={
                        "model": self.model,
                        "input": batch,
                        "dimensions": self._dimensions,
                        "normalized": self.normalize,
                        "embedding_type": "float",  # or "base64" for efficiency
                    },
                )
                response.raise_for_status()
                data = response.json()

                # Extract embeddings from response
                if "data" in data:
                    # Sort by index to maintain order
                    sorted_data = sorted(data["data"], key=lambda x: x["index"])
                    batch_embeddings = [item["embedding"] for item in sorted_data]
                    all_embeddings.extend(batch_embeddings)
                else:
                    raise ValueError(f"Unexpected response format: {data}")

            except httpx.HTTPStatusError as e:
                logger.error(f"Jina API error: {e.response.status_code} - {e.response.text}")
                raise
            except Exception as e:
                logger.error(f"Jina embedding failed: {e}")
                raise

        return all_embeddings

    async def embed_chunks(
        self, chunks: list[Chunk], batch_size: int = 32
    ) -> list[tuple[Chunk, list[float]]]:
        """
        Generate embeddings for a list of chunks.

        Args:
            chunks: List of Chunk objects
            batch_size: Batch size for processing

        Returns:
            List of (chunk, embedding) tuples
        """
        if not chunks:
            return []

        texts = [chunk.content for chunk in chunks]
        embeddings = await self.embed_texts(texts, batch_size)

        return list(zip(chunks, embeddings))

    async def is_available(self) -> bool:
        """Check if Jina API is available and key is valid."""
        if not self.api_key:
            return False
        try:
            # Simple test embedding
            await self.embed_text("test")
            return True
        except Exception as e:
            logger.warning(f"Jina API not available: {e}")
            return False

    def compute_similarity(self, embedding1: list[float], embedding2: list[float]) -> float:
        """
        Compute cosine similarity between two embeddings.

        Args:
            embedding1: First embedding
            embedding2: Second embedding

        Returns:
            Cosine similarity score (0-1)
        """
        import numpy as np

        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)

        # If normalized, dot product equals cosine similarity
        if self.normalize:
            return float(np.dot(vec1, vec2))

        # Otherwise compute cosine similarity
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return float(dot_product / (norm1 * norm2))

    async def find_similar(
        self,
        query_embedding: list[float],
        candidate_embeddings: list[list[float]],
        top_k: int = 10,
    ) -> list[tuple[int, float]]:
        """
        Find most similar embeddings to a query.

        Args:
            query_embedding: Query embedding
            candidate_embeddings: List of candidate embeddings
            top_k: Number of results to return

        Returns:
            List of (index, similarity_score) tuples
        """
        import numpy as np

        if not candidate_embeddings:
            return []

        query = np.array(query_embedding)
        candidates = np.array(candidate_embeddings)

        # Compute similarities
        if self.normalize:
            similarities = np.dot(candidates, query)
        else:
            query_norm = np.linalg.norm(query)
            candidate_norms = np.linalg.norm(candidates, axis=1)
            similarities = np.dot(candidates, query) / (candidate_norms * query_norm + 1e-10)

        # Get top-k indices
        top_indices = np.argsort(similarities)[::-1][:top_k]

        return [(int(idx), float(similarities[idx])) for idx in top_indices]


# Default instance (uses settings)
jina_embedding_generator = JinaEmbeddingGenerator()
