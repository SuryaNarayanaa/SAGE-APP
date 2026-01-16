"""
Embedding generation module using Sentence Transformers.
Generates vector embeddings for text chunks for similarity search.
"""

import asyncio
from typing import Optional
import logging

from sentence_transformers import SentenceTransformer
import numpy as np

from ..config.settings import settings
from .chunking import Chunk


logger = logging.getLogger(__name__)


class EmbeddingGenerator:
    """
    Generates embeddings for text using Sentence Transformers.
    Supports batch processing and caching.
    """

    def __init__(self, model_name: str = None, device: str = "cpu", normalize: bool = True):
        """
        Initialize embedding generator.

        Args:
            model_name: Sentence transformer model name
            device: Device to run model on ('cpu', 'cuda', 'mps')
            normalize: Whether to L2 normalize embeddings
        """
        self.model_name = model_name or settings.embedding_model
        self.device = device
        self.normalize = normalize
        self._model = None

    @property
    def model(self) -> SentenceTransformer:
        """Lazy-load the embedding model."""
        if self._model is None:
            logger.info(f"Loading embedding model: {self.model_name}")
            try:
                # Try loading with local_files_only=True first to avoid HF timeouts
                self._model = SentenceTransformer(
                    self.model_name, device=self.device, trust_remote_code=True
                )
            except Exception as e:
                logger.warning(
                    f"Failed to load model locally or from cache: {e}. Attempting download..."
                )
                # Fallback to normal loading (will try to download)
                self._model = SentenceTransformer(self.model_name, device=self.device)
        return self._model

    @property
    def dimensions(self) -> int:
        """Get embedding dimensions."""
        return self.model.get_sentence_embedding_dimension()

    async def embed_text(self, text: str) -> list[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            Embedding as list of floats
        """
        embedding = await asyncio.to_thread(
            self.model.encode, text, normalize_embeddings=self.normalize
        )
        return embedding.tolist()

    async def embed_texts(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        """
        Generate embeddings for multiple texts.

        Args:
            texts: List of texts to embed
            batch_size: Batch size for processing

        Returns:
            List of embeddings
        """
        if not texts:
            return []

        embeddings = await asyncio.to_thread(
            self.model.encode,
            texts,
            batch_size=batch_size,
            normalize_embeddings=self.normalize,
            show_progress_bar=len(texts) > 100,
        )
        return embeddings.tolist()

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

    def compute_similarity(self, embedding1: list[float], embedding2: list[float]) -> float:
        """
        Compute cosine similarity between two embeddings.

        Args:
            embedding1: First embedding
            embedding2: Second embedding

        Returns:
            Cosine similarity score (0-1)
        """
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


class EmbeddingCache:
    """Simple in-memory cache for embeddings."""

    def __init__(self, max_size: int = 10000):
        self.max_size = max_size
        self._cache: dict[str, list[float]] = {}

    def get(self, text: str) -> Optional[list[float]]:
        """Get cached embedding for text."""
        # Use hash of text as key
        key = str(hash(text))
        return self._cache.get(key)

    def set(self, text: str, embedding: list[float]) -> None:
        """Cache embedding for text."""
        if len(self._cache) >= self.max_size:
            # Simple eviction: remove oldest entries
            keys_to_remove = list(self._cache.keys())[: self.max_size // 2]
            for key in keys_to_remove:
                del self._cache[key]

        key = str(hash(text))
        self._cache[key] = embedding

    def clear(self) -> None:
        """Clear the cache."""
        self._cache.clear()


# Default instances
embedding_generator = EmbeddingGenerator()
embedding_cache = EmbeddingCache()
