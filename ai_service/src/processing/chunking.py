"""
Text chunking module for splitting documents into semantic chunks.
Supports various chunking strategies with overlap for context preservation.

Includes:
- TextChunker: Paragraph/sentence-based chunking with overlap
- SemanticChunker: Embedding-based chunking using semantic similarity
"""

import logging
import re
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Optional

from ..config.settings import settings

# Numpy is optional - only required for SemanticChunker
try:
    import numpy as np

    _numpy_available = True
except ImportError:
    np = None  # type: ignore
    _numpy_available = False

if TYPE_CHECKING:
    from .embeddings import EmbeddingGenerator

logger = logging.getLogger(__name__)


class ChunkingStrategy(str, Enum):
    """Available chunking strategies."""

    PARAGRAPH = "paragraph"  # Default: Split by paragraphs/sentences
    SEMANTIC = "semantic"  # Use embeddings to find semantic breakpoints
    FIXED = "fixed"  # Fixed-size character splits


@dataclass
class Chunk:
    """Represents a text chunk with metadata."""

    content: str
    chunk_index: int
    start_char: int
    end_char: int

    # Source location information
    page_number: Optional[int] = None
    timestamp_start: Optional[float] = None
    timestamp_end: Optional[float] = None

    # Reference back to source
    source_id: Optional[str] = None
    document_id: Optional[str] = None

    @property
    def char_count(self) -> int:
        return len(self.content)

    @property
    def word_count(self) -> int:
        return len(self.content.split())


class TextChunker:
    """
    Splits text into semantic chunks with configurable size and overlap.
    Uses sentence and paragraph boundaries for natural splitting.
    """

    # Sentence ending patterns
    SENTENCE_ENDINGS = re.compile(r"(?<=[.!?])\s+")

    # Paragraph break patterns
    PARAGRAPH_BREAKS = re.compile(r"\n\n+")

    def __init__(
        self,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
        min_chunk_size: Optional[int] = None,
        respect_sentences: bool = True,
    ):
        """
        Initialize text chunker.

        Args:
            chunk_size: Target chunk size in characters
            chunk_overlap: Overlap between chunks
            min_chunk_size: Minimum chunk size (smaller chunks are merged)
            respect_sentences: Try to break at sentence boundaries
        """
        self.chunk_size = chunk_size or settings.chunk_size
        self.chunk_overlap = chunk_overlap or settings.chunk_overlap
        self.min_chunk_size = min_chunk_size or settings.min_chunk_size
        self.respect_sentences = respect_sentences

    def chunk_text(
        self,
        text: str,
        source_id: Optional[str] = None,
        document_id: Optional[str] = None,
        page_number: Optional[int] = None,
    ) -> list[Chunk]:
        """
        Split text into chunks.

        Args:
            text: Text to split
            source_id: ID of the source content
            document_id: ID of the parent document
            page_number: Page number if from paginated source

        Returns:
            List of Chunk objects
        """
        if not text or not text.strip():
            return []

        text = text.strip()

        # First split by paragraphs
        paragraphs = self.PARAGRAPH_BREAKS.split(text)

        chunks = []
        current_chunk = ""
        current_start = 0
        chunk_index = 0

        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue

            # If paragraph fits in current chunk
            if len(current_chunk) + len(paragraph) + 1 <= self.chunk_size:
                if current_chunk:
                    current_chunk += "\n\n"
                current_chunk += paragraph
            else:
                # Save current chunk if it exists
                if current_chunk and len(current_chunk) >= self.min_chunk_size:
                    chunks.append(
                        Chunk(
                            content=current_chunk,
                            chunk_index=chunk_index,
                            start_char=current_start,
                            end_char=current_start + len(current_chunk),
                            page_number=page_number,
                            source_id=source_id,
                            document_id=document_id,
                        )
                    )
                    chunk_index += 1

                    # Calculate start for next chunk with overlap
                    if self.chunk_overlap > 0:
                        overlap_text = self._get_overlap_text(current_chunk)
                        current_start = current_start + len(current_chunk) - len(overlap_text)
                        current_chunk = overlap_text + "\n\n" + paragraph
                    else:
                        current_start = current_start + len(current_chunk)
                        current_chunk = paragraph
                else:
                    # Chunk too small, include in current
                    if current_chunk:
                        current_chunk += "\n\n"
                    current_chunk += paragraph

                # If paragraph itself is too large, split it
                if len(current_chunk) > self.chunk_size:
                    sub_chunks = self._split_large_paragraph(
                        current_chunk,
                        current_start,
                        chunk_index,
                        page_number,
                        source_id,
                        document_id,
                    )
                    if sub_chunks:
                        chunks.extend(sub_chunks[:-1])
                        chunk_index += len(sub_chunks) - 1
                        current_chunk = sub_chunks[-1].content
                        current_start = sub_chunks[-1].start_char

        # Don't forget the last chunk
        if current_chunk and len(current_chunk) >= self.min_chunk_size:
            chunks.append(
                Chunk(
                    content=current_chunk,
                    chunk_index=chunk_index,
                    start_char=current_start,
                    end_char=current_start + len(current_chunk),
                    page_number=page_number,
                    source_id=source_id,
                    document_id=document_id,
                )
            )

        return chunks

    def _get_overlap_text(self, text: str) -> str:
        """
        Get overlap text from the end of a chunk.
        Tries to end at a sentence boundary.
        """
        if len(text) <= self.chunk_overlap:
            return text

        overlap_text = text[-self.chunk_overlap :]

        if self.respect_sentences:
            # Try to find a sentence start in the overlap
            sentences = self.SENTENCE_ENDINGS.split(overlap_text)
            if len(sentences) > 1:
                # Return from the start of the second sentence
                first_sentence_len = len(sentences[0]) + 1  # +1 for space
                if first_sentence_len < len(overlap_text):
                    return overlap_text[first_sentence_len:]

        return overlap_text

    def _split_large_paragraph(
        self,
        paragraph: str,
        start_offset: int,
        chunk_index: int,
        page_number: Optional[int],
        source_id: Optional[str],
        document_id: Optional[str],
    ) -> list[Chunk]:
        """Split a large paragraph into smaller chunks by sentences."""
        chunks = []

        if self.respect_sentences:
            sentences = self.SENTENCE_ENDINGS.split(paragraph)
        else:
            # Split by chunk size directly
            sentences = [
                paragraph[i : i + self.chunk_size]
                for i in range(0, len(paragraph), self.chunk_size - self.chunk_overlap)
            ]

        current_chunk = ""
        current_start = start_offset

        for sentence in sentences:
            if len(current_chunk) + len(sentence) + 1 <= self.chunk_size:
                if current_chunk:
                    current_chunk += " "
                current_chunk += sentence
            else:
                if current_chunk:
                    chunks.append(
                        Chunk(
                            content=current_chunk,
                            chunk_index=chunk_index,
                            start_char=current_start,
                            end_char=current_start + len(current_chunk),
                            page_number=page_number,
                            source_id=source_id,
                            document_id=document_id,
                        )
                    )
                    chunk_index += 1
                    current_start += len(current_chunk)

                current_chunk = sentence

        # Last chunk
        if current_chunk:
            chunks.append(
                Chunk(
                    content=current_chunk,
                    chunk_index=chunk_index,
                    start_char=current_start,
                    end_char=current_start + len(current_chunk),
                    page_number=page_number,
                    source_id=source_id,
                    document_id=document_id,
                )
            )

        return chunks

    def chunk_by_time(
        self,
        segments: list[dict],
        segment_duration: float = 30.0,
        source_id: Optional[str] = None,
        document_id: Optional[str] = None,
    ) -> list[Chunk]:
        """
        Chunk timestamped segments (from audio/video).

        Args:
            segments: List of segments with 'text', 'start', 'end' keys
            segment_duration: Target duration per chunk in seconds
            source_id: Source identifier
            document_id: Document identifier

        Returns:
            List of time-aware chunks
        """
        if not segments:
            return []

        chunks = []
        current_text = ""
        current_start = segments[0].get("start", 0)
        chunk_index = 0

        for segment in segments:
            text = segment.get("text", "").strip()
            seg_start = segment.get("start", 0)
            seg_end = segment.get("end", 0)

            if not text:
                continue

            # Check if adding this segment exceeds duration
            if seg_end - current_start > segment_duration and current_text:
                chunks.append(
                    Chunk(
                        content=current_text.strip(),
                        chunk_index=chunk_index,
                        start_char=0,
                        end_char=len(current_text),
                        timestamp_start=current_start,
                        timestamp_end=seg_start,
                        source_id=source_id,
                        document_id=document_id,
                    )
                )
                chunk_index += 1
                current_text = text
                current_start = seg_start
            else:
                if current_text:
                    current_text += " "
                current_text += text

        # Last chunk
        if current_text:
            chunks.append(
                Chunk(
                    content=current_text.strip(),
                    chunk_index=chunk_index,
                    start_char=0,
                    end_char=len(current_text),
                    timestamp_start=current_start,
                    timestamp_end=segments[-1].get("end", 0),
                    source_id=source_id,
                    document_id=document_id,
                )
            )

        return chunks


class SemanticChunker:
    """
    Semantic chunking using embedding similarity to find natural breakpoints.

    This approach splits text into sentences, computes embeddings for each,
    and identifies chunk boundaries where semantic similarity drops significantly.
    This produces more coherent chunks that respect topic boundaries.
    """

    # Sentence splitting pattern
    SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")

    def __init__(
        self,
        chunk_size: Optional[int] = None,
        min_chunk_size: Optional[int] = None,
        similarity_threshold: float = 0.5,
        window_size: int = 3,
        embedding_generator: Optional["EmbeddingGenerator"] = None,
    ):
        """
        Initialize semantic chunker.

        Args:
            chunk_size: Target chunk size in characters (soft limit)
            min_chunk_size: Minimum chunk size before merging
            similarity_threshold: Threshold for detecting topic change (0-1).
                                  Lower = more chunks, higher = fewer chunks.
            window_size: Number of sentences to consider for similarity calculation.
            embedding_generator: Optional EmbeddingGenerator instance (lazy-loaded if None)

        Raises:
            ImportError: If numpy is not installed
        """
        if not _numpy_available:
            raise ImportError(
                "numpy is required for SemanticChunker. Install it with: pip install numpy"
            )

        self.chunk_size = chunk_size or settings.chunk_size
        self.min_chunk_size = min_chunk_size or settings.min_chunk_size
        self.similarity_threshold = similarity_threshold
        self.window_size = window_size
        self._embedding_generator: Optional["EmbeddingGenerator"] = embedding_generator

    @property
    def embedding_generator(self) -> "EmbeddingGenerator":
        """Lazy-load embedding generator to avoid circular imports."""
        if self._embedding_generator is None:
            from .embeddings import EmbeddingGenerator

            self._embedding_generator = EmbeddingGenerator()
        return self._embedding_generator

    def _split_into_sentences(self, text: str) -> list[str]:
        """Split text into sentences."""
        # Use regex to split at sentence boundaries
        sentences = self.SENTENCE_PATTERN.split(text)
        # Filter out empty sentences and strip whitespace
        return [s.strip() for s in sentences if s.strip()]

    def _compute_similarity(self, embedding1: list[float], embedding2: list[float]) -> float:
        """Compute cosine similarity between two embeddings."""
        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)

        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return float(dot_product / (norm1 * norm2))

    def _find_breakpoints(self, sentences: list[str], embeddings: list[list[float]]) -> list[int]:
        """
        Find semantic breakpoints based on embedding similarity.

        Uses a sliding window approach to compute average similarity
        and identifies breakpoints where similarity drops below threshold.

        Args:
            sentences: List of sentences
            embeddings: Corresponding embeddings for each sentence

        Returns:
            List of indices where chunks should break
        """
        if len(sentences) <= 1:
            return []

        breakpoints = []
        similarities = []

        # Compute similarity between adjacent sentence groups
        for i in range(len(sentences) - 1):
            # Get window of embeddings before and after this point
            before_start = max(0, i - self.window_size + 1)
            after_end = min(len(embeddings), i + self.window_size + 1)

            # Average embeddings in each window
            before_embeddings = embeddings[before_start : i + 1]
            after_embeddings = embeddings[i + 1 : after_end]

            if before_embeddings and after_embeddings:
                # Average embedding for each window
                before_avg = np.mean(before_embeddings, axis=0).tolist()
                after_avg = np.mean(after_embeddings, axis=0).tolist()

                similarity = self._compute_similarity(before_avg, after_avg)
                similarities.append(similarity)
            else:
                similarities.append(1.0)  # High similarity = no break

        # Find breakpoints where similarity drops below threshold
        for i, sim in enumerate(similarities):
            if sim < self.similarity_threshold:
                breakpoints.append(i + 1)  # Break after sentence i

        return breakpoints

    def _merge_small_chunks(
        self,
        sentences: list[str],
        breakpoints: list[int],
    ) -> list[tuple[int, int]]:
        """
        Merge chunks that are too small.

        Args:
            sentences: List of sentences
            breakpoints: Indices where to break

        Returns:
            List of (start_idx, end_idx) tuples for each chunk
        """
        # Create initial chunks from breakpoints
        chunk_ranges = []
        start = 0
        for bp in breakpoints:
            if bp > start:
                chunk_ranges.append((start, bp))
                start = bp
        # Don't forget the last chunk
        if start < len(sentences):
            chunk_ranges.append((start, len(sentences)))

        # Merge small chunks
        merged = []
        current_start = 0
        current_end = 0

        for start, end in chunk_ranges:
            chunk_text = " ".join(sentences[start:end])

            if not merged:
                current_start = start
                current_end = end
            elif len(chunk_text) < self.min_chunk_size:
                # Merge with previous chunk
                current_end = end
            else:
                # Check if current accumulated chunk is large enough
                current_text = " ".join(sentences[current_start:current_end])
                if len(current_text) >= self.min_chunk_size:
                    merged.append((current_start, current_end))
                    current_start = start
                    current_end = end
                else:
                    # Extend current chunk
                    current_end = end

        # Add final chunk
        if current_start < len(sentences):
            merged.append((current_start, current_end or len(sentences)))

        return merged if merged else [(0, len(sentences))]

    async def chunk_text(
        self,
        text: str,
        source_id: Optional[str] = None,
        document_id: Optional[str] = None,
        page_number: Optional[int] = None,
    ) -> list[Chunk]:
        """
        Split text into semantically coherent chunks.

        Args:
            text: Text to split
            source_id: ID of the source content
            document_id: ID of the parent document
            page_number: Page number if from paginated source

        Returns:
            List of Chunk objects
        """
        if not text or not text.strip():
            return []

        text = text.strip()

        # Split into sentences
        sentences = self._split_into_sentences(text)

        if not sentences:
            return []

        # For very short texts, return as single chunk
        if len(sentences) <= 2 or len(text) <= self.min_chunk_size:
            return [
                Chunk(
                    content=text,
                    chunk_index=0,
                    start_char=0,
                    end_char=len(text),
                    page_number=page_number,
                    source_id=source_id,
                    document_id=document_id,
                )
            ]

        # Generate embeddings for all sentences
        logger.debug(f"Computing embeddings for {len(sentences)} sentences")
        embeddings = await self.embedding_generator.embed_texts(sentences)

        # Find semantic breakpoints
        breakpoints = self._find_breakpoints(sentences, embeddings)
        logger.debug(f"Found {len(breakpoints)} semantic breakpoints")

        # Merge small chunks and get final chunk ranges
        chunk_ranges = self._merge_small_chunks(sentences, breakpoints)

        # Create chunks
        chunks = []
        char_offset = 0

        for chunk_idx, (start_idx, end_idx) in enumerate(chunk_ranges):
            chunk_sentences = sentences[start_idx:end_idx]
            chunk_content = " ".join(chunk_sentences)

            # Calculate character positions
            start_char = text.find(chunk_sentences[0]) if chunk_sentences else 0
            if start_char == -1:
                start_char = char_offset

            chunks.append(
                Chunk(
                    content=chunk_content,
                    chunk_index=chunk_idx,
                    start_char=start_char,
                    end_char=start_char + len(chunk_content),
                    page_number=page_number,
                    source_id=source_id,
                    document_id=document_id,
                )
            )

            char_offset = start_char + len(chunk_content)

        logger.info(
            f"Semantic chunking: {len(text)} chars -> {len(chunks)} chunks "
            f"(avg {len(text) // max(len(chunks), 1)} chars/chunk)"
        )

        return chunks

    def chunk_text_sync(
        self,
        text: str,
        source_id: Optional[str] = None,
        document_id: Optional[str] = None,
        page_number: Optional[int] = None,
    ) -> list[Chunk]:
        """
        Synchronous wrapper for chunk_text.

        Falls back to TextChunker if async is not available.
        """
        import asyncio

        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # We're in an async context, use create_task or run in executor
                # Fall back to TextChunker for sync calls in async context
                logger.warning(
                    "Cannot run async chunking in running loop, falling back to TextChunker"
                )
                return TextChunker(
                    chunk_size=self.chunk_size,
                    min_chunk_size=self.min_chunk_size,
                ).chunk_text(text, source_id, document_id, page_number)
            else:
                return loop.run_until_complete(
                    self.chunk_text(text, source_id, document_id, page_number)
                )
        except RuntimeError:
            # No event loop, create one
            return asyncio.run(self.chunk_text(text, source_id, document_id, page_number))


def get_chunker(
    strategy: ChunkingStrategy = ChunkingStrategy.PARAGRAPH,
) -> TextChunker | SemanticChunker:
    """
    Factory function to get a chunker based on strategy.

    Args:
        strategy: The chunking strategy to use

    Returns:
        Appropriate chunker instance
    """
    if strategy == ChunkingStrategy.SEMANTIC:
        return SemanticChunker()
    elif strategy == ChunkingStrategy.FIXED:
        # Fixed chunker uses TextChunker without sentence respect
        return TextChunker(respect_sentences=False)
    else:
        return TextChunker()


# Default chunker instance
chunker = TextChunker()

# Lazy semantic chunker - only instantiate when numpy is available
_semantic_chunker: Optional[SemanticChunker] = None


def get_semantic_chunker() -> SemanticChunker:
    """Get the default semantic chunker instance (lazy-loaded)."""
    global _semantic_chunker
    if _semantic_chunker is None:
        _semantic_chunker = SemanticChunker()
    return _semantic_chunker
