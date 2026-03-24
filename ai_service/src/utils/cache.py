"""
Multi-level caching system for embeddings, queries, and responses.
Supports both in-memory and Redis-based caching.
"""

import asyncio
import hashlib
import json
import logging
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Generic, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass
class CacheEntry(Generic[T]):
    """A cache entry with metadata."""

    value: T
    created_at: datetime = field(default_factory=datetime.now)
    accessed_at: datetime = field(default_factory=datetime.now)
    ttl_seconds: Optional[int] = None
    access_count: int = 0

    @property
    def is_expired(self) -> bool:
        if self.ttl_seconds is None:
            return False
        age = (datetime.now() - self.created_at).total_seconds()
        return age > self.ttl_seconds

    def touch(self):
        """Update access time and count."""
        self.accessed_at = datetime.now()
        self.access_count += 1


class LRUCache(Generic[T]):
    """
    Thread-safe LRU cache with TTL support.
    Uses OrderedDict for efficient LRU eviction.
    """

    def __init__(self, max_size: int = 1000, default_ttl: Optional[int] = None):
        """
        Initialize LRU cache.

        Args:
            max_size: Maximum number of entries
            default_ttl: Default TTL in seconds (None = no expiry)
        """
        self.max_size = max_size
        self.default_ttl = default_ttl
        self._cache: OrderedDict[str, CacheEntry[T]] = OrderedDict()
        self._lock = asyncio.Lock()
        self._stats = {"hits": 0, "misses": 0, "evictions": 0}

    async def get(self, key: str) -> Optional[T]:
        """
        Get value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value or None
        """
        async with self._lock:
            entry = self._cache.get(key)

            if entry is None:
                self._stats["misses"] += 1
                return None

            if entry.is_expired:
                del self._cache[key]
                self._stats["misses"] += 1
                return None

            # Move to end (most recently used)
            self._cache.move_to_end(key)
            entry.touch()
            self._stats["hits"] += 1

            return entry.value

    async def set(self, key: str, value: T, ttl: Optional[int] = None):
        """
        Set value in cache.

        Args:
            key: Cache key
            value: Value to cache
            ttl: TTL in seconds (overrides default)
        """
        async with self._lock:
            # Evict if at capacity
            while len(self._cache) >= self.max_size:
                oldest_key = next(iter(self._cache))
                del self._cache[oldest_key]
                self._stats["evictions"] += 1

            entry = CacheEntry(
                value=value, ttl_seconds=ttl if ttl is not None else self.default_ttl
            )
            self._cache[key] = entry
            self._cache.move_to_end(key)

    async def delete(self, key: str) -> bool:
        """Delete a key from cache."""
        async with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    async def clear(self):
        """Clear all cache entries."""
        async with self._lock:
            self._cache.clear()

    async def cleanup_expired(self) -> int:
        """Remove all expired entries."""
        async with self._lock:
            expired_keys = [key for key, entry in self._cache.items() if entry.is_expired]
            for key in expired_keys:
                del self._cache[key]
            return len(expired_keys)

    @property
    def stats(self) -> dict:
        """Get cache statistics."""
        total = self._stats["hits"] + self._stats["misses"]
        hit_rate = self._stats["hits"] / total if total > 0 else 0
        return {**self._stats, "size": len(self._cache), "hit_rate": hit_rate}


class EmbeddingCache:
    """
    Specialized cache for text embeddings.
    Uses content hash as key for deduplication.
    """

    def __init__(self, max_size: int = 10000):
        """
        Initialize embedding cache.

        Args:
            max_size: Maximum number of embeddings
        """
        self._cache = LRUCache[list[float]](max_size=max_size)

    def _hash_text(
        self,
        text: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        version: Optional[str] = None,
    ) -> str:
        """Create a hash key for text."""
        normalized = text.strip().lower()
        backend_key = "|".join(
            [
                normalized,
                provider or "unknown-provider",
                model or "unknown-model",
                version or "unknown-version",
            ]
        )
        return hashlib.sha256(backend_key.encode()).hexdigest()[:32]

    async def get(
        self,
        text: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        version: Optional[str] = None,
    ) -> Optional[list[float]]:
        """Get cached embedding for text."""
        key = self._hash_text(text, provider=provider, model=model, version=version)
        return await self._cache.get(key)

    async def set(
        self,
        text: str,
        embedding: list[float],
        provider: Optional[str] = None,
        model: Optional[str] = None,
        version: Optional[str] = None,
    ):
        """Cache embedding for text."""
        key = self._hash_text(text, provider=provider, model=model, version=version)
        await self._cache.set(key, embedding)

    async def get_batch(
        self,
        texts: list[str],
        provider: Optional[str] = None,
        model: Optional[str] = None,
        version: Optional[str] = None,
    ) -> dict[str, Optional[list[float]]]:
        """Get cached embeddings for multiple texts."""
        results = {}
        for text in texts:
            results[text] = await self.get(
                text, provider=provider, model=model, version=version
            )
        return results

    async def set_batch(
        self,
        embeddings: dict[str, list[float]],
        provider: Optional[str] = None,
        model: Optional[str] = None,
        version: Optional[str] = None,
    ):
        """Cache multiple embeddings."""
        for text, embedding in embeddings.items():
            await self.set(
                text,
                embedding,
                provider=provider,
                model=model,
                version=version,
            )

    @property
    def stats(self) -> dict:
        """Get cache statistics."""
        return self._cache.stats


class QueryCache:
    """
    Cache for search queries and their results.
    Stores full search results for repeated queries.
    """

    def __init__(
        self,
        max_size: int = 500,
        ttl_seconds: int = 3600,  # 1 hour default
    ):
        """
        Initialize query cache.

        Args:
            max_size: Maximum cached queries
            ttl_seconds: Time-to-live for entries
        """
        self._cache = LRUCache[dict](max_size=max_size, default_ttl=ttl_seconds)

    def _make_key(
        self, query: str, search_type: str = "hybrid", filters: Optional[dict] = None
    ) -> str:
        """Create cache key from query parameters."""
        key_parts = [query.strip().lower(), search_type]
        if filters:
            key_parts.append(json.dumps(filters, sort_keys=True))
        combined = "|".join(key_parts)
        return hashlib.sha256(combined.encode()).hexdigest()[:32]

    async def get(
        self, query: str, search_type: str = "hybrid", filters: Optional[dict] = None
    ) -> Optional[dict]:
        """Get cached search results."""
        key = self._make_key(query, search_type, filters)
        return await self._cache.get(key)

    async def set(
        self,
        query: str,
        results: dict,
        search_type: str = "hybrid",
        filters: Optional[dict] = None,
        ttl: Optional[int] = None,
    ):
        """Cache search results."""
        key = self._make_key(query, search_type, filters)
        await self._cache.set(key, results, ttl)

    async def invalidate_for_document(self, document_id: str):
        """
        Invalidate cache entries related to a document.
        Called when document is updated/deleted.
        """
        # For now, clear all - could be smarter with tagging
        await self._cache.clear()
        logger.info(f"Invalidated query cache for document {document_id}")

    @property
    def stats(self) -> dict:
        """Get cache statistics."""
        return self._cache.stats


class AnswerCache:
    """
    Cache for generated answers.
    Stores complete RAG responses.
    """

    def __init__(
        self,
        max_size: int = 200,
        ttl_seconds: int = 1800,  # 30 minutes default
    ):
        """
        Initialize answer cache.

        Args:
            max_size: Maximum cached answers
            ttl_seconds: Time-to-live
        """
        self._cache = LRUCache[dict](max_size=max_size, default_ttl=ttl_seconds)

    def _make_key(self, question: str, context_hash: str, model: str) -> str:
        """Create cache key for answer."""
        combined = f"{question.strip().lower()}|{context_hash}|{model}"
        return hashlib.sha256(combined.encode()).hexdigest()[:32]

    async def get(self, question: str, context_ids: list[str], model: str) -> Optional[dict]:
        """Get cached answer."""
        context_hash = hashlib.sha256("|".join(sorted(context_ids)).encode()).hexdigest()[:16]
        key = self._make_key(question, context_hash, model)
        return await self._cache.get(key)

    async def set(
        self,
        question: str,
        context_ids: list[str],
        model: str,
        answer: dict,
        ttl: Optional[int] = None,
    ):
        """Cache generated answer."""
        context_hash = hashlib.sha256("|".join(sorted(context_ids)).encode()).hexdigest()[:16]
        key = self._make_key(question, context_hash, model)
        await self._cache.set(key, answer, ttl)

    @property
    def stats(self) -> dict:
        """Get cache statistics."""
        return self._cache.stats


class CacheManager:
    """
    Unified cache manager for all cache types.
    Provides centralized access and statistics.
    """

    def __init__(self):
        """Initialize all caches."""
        self.embeddings = EmbeddingCache(max_size=10000)
        self.queries = QueryCache(max_size=500)
        self.answers = AnswerCache(max_size=200)

        self._cleanup_task: Optional[asyncio.Task] = None

    async def start_cleanup_task(self, interval_seconds: int = 300):
        """Start background task to cleanup expired entries."""

        async def cleanup_loop():
            while True:
                await asyncio.sleep(interval_seconds)
                await self.cleanup_all()

        self._cleanup_task = asyncio.create_task(cleanup_loop())

    async def stop_cleanup_task(self):
        """Stop the cleanup task."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

    async def cleanup_all(self) -> dict:
        """Cleanup expired entries in all caches."""
        results = {
            "embeddings": await self.embeddings._cache.cleanup_expired(),
            "queries": await self.queries._cache.cleanup_expired(),
            "answers": await self.answers._cache.cleanup_expired(),
        }
        if sum(results.values()) > 0:
            logger.info(f"Cache cleanup: {results}")
        return results

    async def clear_all(self):
        """Clear all caches."""
        await self.embeddings._cache.clear()
        await self.queries._cache.clear()
        await self.answers._cache.clear()
        logger.info("All caches cleared")

    def get_stats(self) -> dict:
        """Get statistics for all caches."""
        return {
            "embeddings": self.embeddings.stats,
            "queries": self.queries.stats,
            "answers": self.answers.stats,
        }


# Singleton instance
cache_manager = CacheManager()
