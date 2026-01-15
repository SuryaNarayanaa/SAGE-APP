"""
Unit tests for the caching system.
"""

import pytest
import asyncio
from datetime import datetime, timedelta


class TestLRUCache:
    """Tests for LRUCache class."""

    @pytest.fixture
    def cache(self):
        """Create a test cache instance."""
        from src.utils.cache import LRUCache

        return LRUCache[str](max_size=3, default_ttl=60)

    @pytest.mark.asyncio
    async def test_set_and_get(self, cache):
        """Test basic set and get operations."""
        await cache.set("key1", "value1")
        result = await cache.get("key1")
        assert result == "value1"

    @pytest.mark.asyncio
    async def test_get_missing_key(self, cache):
        """Test getting a non-existent key."""
        result = await cache.get("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_lru_eviction(self, cache):
        """Test LRU eviction when cache is full."""
        await cache.set("key1", "value1")
        await cache.set("key2", "value2")
        await cache.set("key3", "value3")

        # Access key1 to make it most recently used
        await cache.get("key1")

        # Add new key, should evict key2 (least recently used)
        await cache.set("key4", "value4")

        assert await cache.get("key1") == "value1"  # Still there
        assert await cache.get("key2") is None  # Evicted
        assert await cache.get("key3") == "value3"  # Still there
        assert await cache.get("key4") == "value4"  # New key

    @pytest.mark.asyncio
    async def test_ttl_expiration(self):
        """Test TTL-based expiration."""
        from src.utils.cache import LRUCache

        cache = LRUCache[str](max_size=10, default_ttl=1)  # 1 second TTL
        await cache.set("key1", "value1")

        # Should be available immediately
        assert await cache.get("key1") == "value1"

        # Wait for expiration
        await asyncio.sleep(1.1)

        # Should be expired
        assert await cache.get("key1") is None

    @pytest.mark.asyncio
    async def test_delete(self, cache):
        """Test deleting a key."""
        await cache.set("key1", "value1")
        assert await cache.get("key1") == "value1"

        result = await cache.delete("key1")
        assert result is True
        assert await cache.get("key1") is None

    @pytest.mark.asyncio
    async def test_clear(self, cache):
        """Test clearing all entries."""
        await cache.set("key1", "value1")
        await cache.set("key2", "value2")

        await cache.clear()

        assert await cache.get("key1") is None
        assert await cache.get("key2") is None

    @pytest.mark.asyncio
    async def test_stats(self, cache):
        """Test cache statistics."""
        await cache.set("key1", "value1")

        # Hit
        await cache.get("key1")

        # Miss
        await cache.get("nonexistent")

        stats = cache.stats
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["size"] == 1
        assert stats["hit_rate"] == 0.5


class TestEmbeddingCache:
    """Tests for EmbeddingCache class."""

    @pytest.fixture
    def cache(self):
        """Create a test embedding cache."""
        from src.utils.cache import EmbeddingCache

        return EmbeddingCache(max_size=100)

    @pytest.mark.asyncio
    async def test_cache_embedding(self, cache):
        """Test caching and retrieving embeddings."""
        text = "This is a test sentence."
        embedding = [0.1, 0.2, 0.3, 0.4, 0.5]

        await cache.set(text, embedding)
        result = await cache.get(text)

        assert result == embedding

    @pytest.mark.asyncio
    async def test_normalized_text(self, cache):
        """Test that text is normalized before hashing."""
        embedding = [0.1, 0.2, 0.3]

        await cache.set("  Test Text  ", embedding)

        # Should match despite different whitespace/case
        result = await cache.get("test text")
        assert result == embedding

    @pytest.mark.asyncio
    async def test_batch_operations(self, cache):
        """Test batch get/set operations."""
        embeddings = {
            "text1": [0.1, 0.2],
            "text2": [0.3, 0.4],
        }

        await cache.set_batch(embeddings)

        results = await cache.get_batch(["text1", "text2", "text3"])

        assert results["text1"] == [0.1, 0.2]
        assert results["text2"] == [0.3, 0.4]
        assert results["text3"] is None


class TestQueryCache:
    """Tests for QueryCache class."""

    @pytest.fixture
    def cache(self):
        """Create a test query cache."""
        from src.utils.cache import QueryCache

        return QueryCache(max_size=50, ttl_seconds=3600)

    @pytest.mark.asyncio
    async def test_cache_query_results(self, cache):
        """Test caching search results."""
        query = "What is SAGE?"
        results = {"chunks": [{"id": "1", "content": "SAGE is..."}]}

        await cache.set(query, results)
        cached = await cache.get(query)

        assert cached == results

    @pytest.mark.asyncio
    async def test_different_search_types(self, cache):
        """Test that different search types are cached separately."""
        query = "test query"
        vector_results = {"source": "vector"}
        graph_results = {"source": "graph"}

        await cache.set(query, vector_results, search_type="vector")
        await cache.set(query, graph_results, search_type="graph")

        assert await cache.get(query, search_type="vector") == vector_results
        assert await cache.get(query, search_type="graph") == graph_results

    @pytest.mark.asyncio
    async def test_filters_affect_cache_key(self, cache):
        """Test that filters create different cache keys."""
        query = "test query"

        await cache.set(query, {"filtered": False})
        await cache.set(query, {"filtered": True}, filters={"doc_id": "123"})

        assert (await cache.get(query))["filtered"] is False
        assert (await cache.get(query, filters={"doc_id": "123"}))["filtered"] is True


class TestCacheManager:
    """Tests for CacheManager class."""

    @pytest.fixture
    def manager(self):
        """Create a test cache manager."""
        from src.utils.cache import CacheManager

        return CacheManager()

    @pytest.mark.asyncio
    async def test_all_caches_available(self, manager):
        """Test that all cache types are available."""
        assert hasattr(manager, "embeddings")
        assert hasattr(manager, "queries")
        assert hasattr(manager, "answers")

    @pytest.mark.asyncio
    async def test_clear_all(self, manager):
        """Test clearing all caches."""
        await manager.embeddings.set("text", [0.1, 0.2])
        await manager.queries.set("query", {"result": True})

        await manager.clear_all()

        assert await manager.embeddings.get("text") is None
        assert await manager.queries.get("query") is None

    def test_get_stats(self, manager):
        """Test getting stats from all caches."""
        stats = manager.get_stats()

        assert "embeddings" in stats
        assert "queries" in stats
        assert "answers" in stats
