"""
Text chunking module for splitting documents into semantic chunks.
Supports various chunking strategies with overlap for context preservation.
"""

from dataclasses import dataclass
from typing import Optional
import logging
import re

from ..config.settings import settings


logger = logging.getLogger(__name__)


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
        chunk_size: int = None,
        chunk_overlap: int = None,
        min_chunk_size: int = None,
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
                        current_start = (
                            current_start + len(current_chunk) - len(overlap_text)
                        )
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


# Default chunker instance
chunker = TextChunker()
