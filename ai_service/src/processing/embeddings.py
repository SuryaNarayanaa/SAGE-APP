"""
Embedding generation module with Jina AI API (primary) and Sentence Transformers (fallback).
Uses Jina AI's FREE tier (10M tokens/month) for high-quality embeddings via API.
Falls back to local Sentence Transformers if Jina is unavailable.
"""

import asyncio
import logging
from typing import Optional

import numpy as np

from ..config.settings import settings
from .chunking import Chunk

logger = logging.getLogger(__name__)


class EmbeddingGenerator:
    """
    Generates embeddings using Jina AI API (primary) or Sentence Transformers (fallback).

    Priority:
    1. Jina AI API (FREE 10M tokens/month, high quality)
    2. Local Sentence Transformers (unlimited, offline)
    """

    def __init__(
        self,
        model_name: str = None,
        device: str = "cpu",
        normalize: bool = True,
        prefer_api: bool = True,
    ):
        """
        Initialize embedding generator.

        Args:
            model_name: Sentence transformer model name (for fallback)
            device: Device to run local model on ('cpu', 'cuda', 'mps')
            normalize: Whether to L2 normalize embeddings
            prefer_api: Whether to prefer Jina API over local (default: True)
        """
        self.model_name = model_name or settings.embedding_model
        self.device = device
        self.normalize = normalize
        self.prefer_api = prefer_api
        self._local_model = None
        self._jina_client = None
        self._use_jina: Optional[bool] = None  # Will be determined on first use
        self._active_backend: Optional[str] = None

    @property
    def backend_policy(self) -> str:
        """Configured backend policy."""
        return settings.embedding_backend.lower()

    @property
    def provider_name(self) -> str:
        """Return the active embedding provider name."""
        if self._active_backend == "jina":
            return "jina"
        if self._active_backend == "local":
            return "sentence_transformers"
        if self._use_jina is True:
            return "jina"
        return "sentence_transformers"

    @property
    def active_model_name(self) -> str:
        """Return the currently selected model name."""
        if self.provider_name == "jina":
            return settings.jina_embedding_model
        return self.model_name

    @property
    def embedding_version(self) -> str:
        """Return the logical embedding version."""
        return settings.embedding_version

    async def ensure_backend_selected(self) -> None:
        """Resolve and lock the backend before cache or indexing decisions."""
        await self._should_use_jina()

    @property
    def jina_client(self):
        """Lazy-load the Jina embedding client."""
        if self._jina_client is None:
            from .jina_embeddings import JinaEmbeddingGenerator

            self._jina_client = JinaEmbeddingGenerator()
        return self._jina_client

    @property
    def local_model(self):
        """Lazy-load the local Sentence Transformer model."""
        if self._local_model is None:
            from sentence_transformers import SentenceTransformer

            logger.info(f"Loading local embedding model: {self.model_name}")
            try:
                self._local_model = SentenceTransformer(
                    self.model_name, device=self.device, trust_remote_code=True
                )
            except Exception as e:
                logger.warning(f"Failed to load model locally: {e}. Attempting download...")
                self._local_model = SentenceTransformer(self.model_name, device=self.device)
        return self._local_model

    async def _should_use_jina(self) -> bool:
        """Determine if Jina API should be used."""
        if self._active_backend == "jina":
            return True
        if self._active_backend == "local":
            return False

        if self._use_jina is not None:
            return self._use_jina

        if self.backend_policy == "local":
            self._use_jina = False
            self._active_backend = "local"
            return False

        if self.backend_policy == "jina" and not settings.jina_api_key:
            raise RuntimeError(
                "Embedding backend is locked to Jina, but no Jina API key is configured."
            )

        if not self.prefer_api:
            self._use_jina = False
            self._active_backend = "local"
            return False

        # Check if Jina API key is configured and API is available
        if settings.jina_api_key:
            try:
                is_available = await self.jina_client.is_available()
                if self.backend_policy == "jina" and not is_available:
                    raise RuntimeError(
                        "Embedding backend is locked to Jina, but Jina is not available."
                    )
                self._use_jina = is_available
                if is_available:
                    self._active_backend = "jina"
                    logger.info("Using Jina AI API for embeddings (FREE tier)")
                else:
                    logger.warning("Jina API not available, falling back to local model")
            except Exception as e:
                if self.backend_policy == "jina":
                    raise
                logger.warning(f"Jina API check failed: {e}, falling back to local model")
                self._use_jina = False
        else:
            logger.info("Jina API key not configured, using local Sentence Transformers")
            self._use_jina = False

        if self._active_backend is None:
            self._active_backend = "jina" if self._use_jina else "local"

        return self._use_jina

    @property
    def dimensions(self) -> int:
        """Get embedding dimensions based on active provider."""
        # If we know we're using Jina, return Jina dimensions
        if self._use_jina is True:
            return settings.jina_embedding_dimensions
        # Otherwise return local model dimensions
        return settings.embedding_dimensions

    async def embed_text(self, text: str) -> list[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            Embedding as list of floats
        """
        if await self._should_use_jina():
            try:
                return await self.jina_client.embed_text(text)
            except Exception as e:
                if self._active_backend == "jina":
                    raise RuntimeError(
                        "Embedding backend drift detected: active backend is Jina, but Jina "
                        "embedding failed. Refusing to silently fall back to a different "
                        "embedding family."
                    ) from e
                logger.warning(f"Jina embedding failed, falling back to local: {e}")

        # Local fallback
        self._active_backend = "local"
        embedding = await asyncio.to_thread(
            self.local_model.encode, text, normalize_embeddings=self.normalize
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

        if await self._should_use_jina():
            try:
                return await self.jina_client.embed_texts(texts, batch_size)
            except Exception as e:
                if self._active_backend == "jina":
                    raise RuntimeError(
                        "Embedding backend drift detected: active backend is Jina, but batch "
                        "embedding failed. Refusing to silently fall back to a different "
                        "embedding family."
                    ) from e
                logger.warning(f"Jina batch embedding failed, falling back to local: {e}")

        # Local fallback
        self._active_backend = "local"
        embeddings = await asyncio.to_thread(
            self.local_model.encode,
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
