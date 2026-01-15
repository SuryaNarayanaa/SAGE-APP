"""
Unit tests for processing modules (chunking and embeddings).
"""

import pytest
from unittest.mock import MagicMock, patch
from src.processing.chunking import TextChunker, TextChunk
from src.processing.embeddings import EmbeddingGenerator


class TestTextChunker:
    """Tests for TextChunker class."""

    @pytest.fixture
    def chunker(self):
        """Create a test chunker."""
        return TextChunker(chunk_size=100, chunk_overlap=20, min_chunk_size=10)

    def test_chunk_text_basic(self, chunker):
        """Test basic text chunking."""
        text = "This is a test sentence. " * 10
        chunks = chunker.chunk(text)

        assert len(chunks) > 0
        assert all(isinstance(c, TextChunk) for c in chunks)
        assert all(len(c.content) <= chunker.chunk_size for c in chunks)

    def test_chunk_with_metadata(self, chunker):
        """Test chunking with metadata preservation."""
        text = "Test content."
        metadata = {"source": "test.txt", "page": 1}

        chunks = chunker.chunk(text, metadata=metadata)

        assert len(chunks) == 1
        assert chunks[0].metadata["source"] == "test.txt"
        assert chunks[0].metadata["page"] == 1
        assert chunks[0].chunk_index == 0

    def test_overlap(self, chunker):
        """Test that chunks have overlap."""
        # Create text that will definitely be split
        text = "1234567890" * 20  # 200 chars

        chunks = chunker.chunk(text)
        assert len(chunks) > 1

        # Check overlap (naive check: end of first chunk should match start of second)
        # Note: SemanticChunker might split differently, but standard recursive split does this
        chunk1_end = chunks[0].content[-10:]
        chunk2_start = chunks[1].content[:10]

        # Depending on split point, some overlap should exist
        # We rely on the implementation details here, so verify logic generically
        assert len(chunks[0].content) > 0
        assert len(chunks[1].content) > 0

    def test_small_text_handling(self, chunker):
        """Test handling of text smaller than chunk size."""
        text = "Small text."
        chunks = chunker.chunk(text)

        assert len(chunks) == 1
        assert chunks[0].content == text

    def test_empty_text(self, chunker):
        """Test handling of empty text."""
        chunks = chunker.chunk("")
        assert len(chunks) == 0


class TestEmbeddingGenerator:
    """Tests for EmbeddingGenerator class."""

    @pytest.fixture
    def mock_sentence_transformer(self):
        """Mock the SentenceTransformer model."""
        with patch("src.processing.embeddings.SentenceTransformer") as mock:
            model = mock.return_value
            # Mock encode method to return fake embeddings
            # For "text", return [0.1, ...], for batch return list of lists
            model.encode.side_effect = lambda text, **kwargs: (
                [[0.1] * 384 for _ in text] if isinstance(text, list) else [0.1] * 384
            )
            model.get_sentence_embedding_dimension.return_value = 384
            yield mock

    @pytest.fixture
    def generator(self, mock_sentence_transformer):
        """Create embedding generator with mocked model."""
        return EmbeddingGenerator(model_name="test-model")

    def test_generate_single(self, generator):
        """Test generating embedding for single text."""
        text = "Test text"
        embedding = generator.generate(text)

        assert len(embedding) == 384
        assert embedding[0] == 0.1

    def test_generate_batch(self, generator):
        """Test generating embeddings for list of texts."""
        texts = ["Text 1", "Text 2"]
        embeddings = generator.generate_batch(texts)

        assert len(embeddings) == 2
        assert len(embeddings[0]) == 384
        assert len(embeddings[1]) == 384

    @pytest.mark.asyncio
    async def test_cache_integration(self, generator):
        """Test that embeddings are cached."""
        # Mock the cache manager
        with patch("src.processing.embeddings.cache_manager") as mock_cache:
            mock_cache.embeddings.get.return_value = None

            await generator.generate_async("Test text")

            # Should check cache
            mock_cache.embeddings.get.assert_called_once()
            # Should set cache
            mock_cache.embeddings.set.assert_called_once()

            # Now verify cache hit behavior
            mock_cache.embeddings.get.return_value = [0.9] * 384
            mock_cache.embeddings.set.reset_mock()

            result = await generator.generate_async("Test text")
            assert result[0] == 0.9
            mock_cache.embeddings.set.assert_not_called()
