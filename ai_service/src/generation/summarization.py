"""
Document summarization module for auto-generating summaries on ingestion.
Provides both extractive and abstractive summarization.
"""

import asyncio
from typing import Optional
from dataclasses import dataclass
import logging

from .llm_client import LLMClient, llm_client
from ..processing.chunking import Chunk


logger = logging.getLogger(__name__)


# Summarization prompts
ABSTRACTIVE_SUMMARY_PROMPT = """Summarize the following document content concisely.
Focus on the main topics, key points, and important conclusions.

Document content:
---
{content}
---

Provide a clear, concise summary in {length} sentences.

Summary:"""


EXTRACTIVE_SUMMARY_PROMPT = """Extract the most important sentences from this document.
Select sentences that best represent the main ideas and key information.

Document content:
---
{content}
---

Extract the {count} most important sentences, one per line:"""


KEY_POINTS_PROMPT = """Identify the key points and main takeaways from this document.

Document content:
---
{content}
---

List the {count} most important key points as bullet points:"""


TOPIC_EXTRACTION_PROMPT = """Identify the main topics discussed in this document.

Document content:
---
{content}
---

Return a JSON array of topic strings:
["topic1", "topic2", "topic3"]"""


@dataclass
class DocumentSummary:
    """Summary information for a document."""

    document_id: str

    # Summaries
    abstractive_summary: str = ""
    extractive_summary: str = ""
    key_points: list[str] = None
    topics: list[str] = None

    # Metadata
    word_count: int = 0
    chunk_count: int = 0
    summary_model: str = ""

    def __post_init__(self):
        if self.key_points is None:
            self.key_points = []
        if self.topics is None:
            self.topics = []

    def to_dict(self) -> dict:
        """Convert to dictionary for storage/API."""
        return {
            "document_id": self.document_id,
            "abstractive_summary": self.abstractive_summary,
            "extractive_summary": self.extractive_summary,
            "key_points": self.key_points,
            "topics": self.topics,
            "word_count": self.word_count,
            "chunk_count": self.chunk_count,
        }


class DocumentSummarizer:
    """
    Generates summaries for documents using LLM.
    Supports both abstractive and extractive approaches.
    """

    def __init__(
        self, llm: LLMClient = None, max_input_chars: int = 8000, default_summary_length: int = 3
    ):
        """
        Initialize summarizer.

        Args:
            llm: LLM client
            max_input_chars: Maximum input characters for LLM
            default_summary_length: Default summary length in sentences
        """
        self.llm = llm or llm_client
        self.max_input_chars = max_input_chars
        self.default_summary_length = default_summary_length

    async def summarize_document(
        self,
        document_id: str,
        chunks: list[Chunk],
        generate_key_points: bool = True,
        generate_topics: bool = True,
    ) -> DocumentSummary:
        """
        Generate comprehensive summary for a document.

        Args:
            document_id: Document identifier
            chunks: Document chunks
            generate_key_points: Extract key points
            generate_topics: Extract topics

        Returns:
            DocumentSummary with all summaries
        """
        if not chunks:
            return DocumentSummary(document_id=document_id)

        # Combine chunk content
        full_text = "\n\n".join(c.content for c in chunks)
        word_count = len(full_text.split())

        # Truncate if needed
        if len(full_text) > self.max_input_chars:
            full_text = self._smart_truncate(full_text, self.max_input_chars)

        # Generate summaries in parallel
        tasks = [self._generate_abstractive(full_text), self._generate_extractive(full_text)]

        if generate_key_points:
            tasks.append(self._extract_key_points(full_text))
        else:
            tasks.append(asyncio.coroutine(lambda: [])())

        if generate_topics:
            tasks.append(self._extract_topics(full_text))
        else:
            tasks.append(asyncio.coroutine(lambda: [])())

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle results
        abstractive = results[0] if not isinstance(results[0], Exception) else ""
        extractive = results[1] if not isinstance(results[1], Exception) else ""
        key_points = results[2] if not isinstance(results[2], Exception) else []
        topics = results[3] if not isinstance(results[3], Exception) else []

        return DocumentSummary(
            document_id=document_id,
            abstractive_summary=abstractive,
            extractive_summary=extractive,
            key_points=key_points,
            topics=topics,
            word_count=word_count,
            chunk_count=len(chunks),
            summary_model=self.llm.model,
        )

    async def _generate_abstractive(self, content: str, length: int = None) -> str:
        """Generate abstractive summary using LLM."""
        try:
            prompt = ABSTRACTIVE_SUMMARY_PROMPT.format(
                content=content, length=length or self.default_summary_length
            )

            response = await self.llm.generate(prompt, temperature=0.3)
            return response.content.strip()

        except Exception as e:
            logger.error(f"Abstractive summarization failed: {e}")
            return ""

    async def _generate_extractive(self, content: str, count: int = 5) -> str:
        """Extract key sentences for extractive summary."""
        try:
            prompt = EXTRACTIVE_SUMMARY_PROMPT.format(content=content, count=count)

            response = await self.llm.generate(prompt, temperature=0.1)
            return response.content.strip()

        except Exception as e:
            logger.error(f"Extractive summarization failed: {e}")
            return ""

    async def _extract_key_points(self, content: str, count: int = 5) -> list[str]:
        """Extract key points from content."""
        try:
            prompt = KEY_POINTS_PROMPT.format(content=content, count=count)

            response = await self.llm.generate(prompt, temperature=0.2)

            # Parse bullet points
            points = []
            for line in response.content.split("\n"):
                line = line.strip()
                if line.startswith(("-", "•", "*", "–")):
                    line = line[1:].strip()
                if line and len(line) > 10:
                    points.append(line)

            return points[:count]

        except Exception as e:
            logger.error(f"Key point extraction failed: {e}")
            return []

    async def _extract_topics(self, content: str) -> list[str]:
        """Extract main topics from content."""
        try:
            prompt = TOPIC_EXTRACTION_PROMPT.format(content=content)
            response = await self.llm.generate(prompt, temperature=0.1)

            # Parse JSON array
            import re
            import json

            match = re.search(r"\[.*?\]", response.content, re.DOTALL)
            if match:
                topics = json.loads(match.group())
                return [str(t) for t in topics if t]

            return []

        except Exception as e:
            logger.error(f"Topic extraction failed: {e}")
            return []

    def _smart_truncate(self, text: str, max_chars: int) -> str:
        """
        Truncate text intelligently, trying to keep complete sentences.

        Args:
            text: Text to truncate
            max_chars: Maximum characters

        Returns:
            Truncated text
        """
        if len(text) <= max_chars:
            return text

        # Try to find sentence boundary
        truncated = text[:max_chars]

        # Look for last sentence ending
        for sep in [". ", "! ", "? ", "\n\n", "\n"]:
            last_sep = truncated.rfind(sep)
            if last_sep > max_chars * 0.8:  # Keep at least 80%
                return truncated[: last_sep + 1]

        # Fallback: truncate at word boundary
        last_space = truncated.rfind(" ")
        if last_space > 0:
            return truncated[:last_space] + "..."

        return truncated + "..."

    async def summarize_for_context(self, chunks: list[Chunk], max_tokens: int = 500) -> str:
        """
        Generate a brief summary for use as context.

        Args:
            chunks: Document chunks
            max_tokens: Maximum output tokens

        Returns:
            Brief summary
        """
        if not chunks:
            return ""

        # Take representative chunks
        content = ""
        for i in [0, len(chunks) // 2, -1]:
            if 0 <= i < len(chunks):
                content += chunks[i].content + "\n\n"

        if len(content) > self.max_input_chars:
            content = self._smart_truncate(content, self.max_input_chars)

        prompt = f"""Provide a very brief summary (2-3 sentences) of this content:

{content}

Brief summary:"""

        try:
            response = await self.llm.generate(prompt, temperature=0.3, max_tokens=max_tokens)
            return response.content.strip()
        except Exception as e:
            logger.error(f"Context summarization failed: {e}")
            return ""


class ChunkSummarizer:
    """
    Summarizes individual chunks for hierarchical summarization.
    Useful for very long documents.
    """

    def __init__(self, llm: LLMClient = None):
        """
        Initialize chunk summarizer.

        Args:
            llm: LLM client
        """
        self.llm = llm or llm_client

    async def summarize_chunks(self, chunks: list[Chunk], max_concurrent: int = 5) -> list[str]:
        """
        Summarize each chunk individually.

        Args:
            chunks: Chunks to summarize
            max_concurrent: Maximum concurrent operations

        Returns:
            List of summaries
        """
        semaphore = asyncio.Semaphore(max_concurrent)

        async def summarize_one(chunk: Chunk) -> str:
            async with semaphore:
                return await self._summarize_chunk(chunk)

        tasks = [summarize_one(chunk) for chunk in chunks]
        return await asyncio.gather(*tasks)

    async def _summarize_chunk(self, chunk: Chunk) -> str:
        """Summarize a single chunk."""
        if len(chunk.content) < 100:
            return chunk.content

        prompt = f"""Summarize this text in 1-2 sentences:

{chunk.content}

Summary:"""

        try:
            response = await self.llm.generate(prompt, temperature=0.2, max_tokens=100)
            return response.content.strip()
        except Exception as e:
            logger.warning(f"Chunk summarization failed: {e}")
            return chunk.content[:200] + "..."

    async def hierarchical_summarize(self, chunks: list[Chunk], levels: int = 2) -> str:
        """
        Perform hierarchical summarization for very long documents.

        Args:
            chunks: Document chunks
            levels: Number of summarization levels

        Returns:
            Final summary
        """
        if not chunks:
            return ""

        current_texts = [c.content for c in chunks]

        for level in range(levels):
            if len(current_texts) <= 3:
                break

            # Group and summarize
            grouped = []
            group_size = max(2, len(current_texts) // 5)

            for i in range(0, len(current_texts), group_size):
                group = current_texts[i : i + group_size]
                combined = "\n\n".join(group)

                prompt = f"""Summarize this section:

{combined[:3000]}

Summary:"""

                try:
                    response = await self.llm.generate(prompt, temperature=0.2)
                    grouped.append(response.content.strip())
                except Exception:
                    grouped.append(combined[:500])

            current_texts = grouped

        # Final summary
        final_content = "\n\n".join(current_texts)

        prompt = f"""Provide a comprehensive summary:

{final_content}

Summary:"""

        try:
            response = await self.llm.generate(prompt, temperature=0.3)
            return response.content.strip()
        except Exception as e:
            logger.error(f"Hierarchical summarization failed: {e}")
            return final_content[:1000]


# Default instances
document_summarizer = DocumentSummarizer()
chunk_summarizer = ChunkSummarizer()
