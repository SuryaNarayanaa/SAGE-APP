"""
Answer synthesizer that generates cited responses from retrieved context.
Combines retrieval results with LLM generation for RAG.
"""

from typing import Optional
from dataclasses import dataclass, field
import logging
import re

from ..retrieval.hybrid_retriever import (
    HybridSearchResult,
    RetrievedContext,
    RetrievalSource,
)
from .llm_client import LLMClient, LLMResponse, llm_client
from .prompts import format_rag_prompt, RAG_SYSTEM_PROMPT


logger = logging.getLogger(__name__)


@dataclass
class Citation:
    """A citation reference in the generated answer."""

    index: int
    source_type: str
    content_snippet: str

    # Source location
    document_id: Optional[str] = None
    chunk_id: Optional[str] = None
    page_number: Optional[int] = None
    timestamp_start: Optional[float] = None
    timestamp_end: Optional[float] = None
    url: Optional[str] = None

    # Additional metadata
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "index": self.index,
            "source_type": self.source_type,
            "snippet": self.content_snippet[:200],
            "document_id": self.document_id,
            "chunk_id": self.chunk_id,
            "page_number": self.page_number,
            "timestamp_start": self.timestamp_start,
            "timestamp_end": self.timestamp_end,
            "url": self.url,
        }


@dataclass
class SynthesizedAnswer:
    """Complete answer with citations."""

    question: str
    answer: str
    citations: list[Citation] = field(default_factory=list)
    confidence: float = 0.0

    # Generation metadata
    model: str = ""
    generation_time_ms: float = 0
    context_used: int = 0

    # Web augmentation
    web_answer: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "question": self.question,
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
            "confidence": self.confidence,
            "model": self.model,
            "generation_time_ms": self.generation_time_ms,
            "context_used": self.context_used,
            "web_answer": self.web_answer,
        }


class AnswerSynthesizer:
    """
    Synthesizes answers from retrieved context using LLM.
    Handles citation tracking and answer formatting.
    """

    def __init__(
        self,
        llm: LLMClient = None,
        max_context_tokens: int = 4000,
        temperature: float = 0.3,
    ):
        """
        Initialize answer synthesizer.

        Args:
            llm: LLM client instance
            max_context_tokens: Maximum tokens for context
            temperature: Generation temperature
        """
        self.llm = llm or llm_client
        self.max_context_tokens = max_context_tokens
        self.temperature = temperature

    async def synthesize(
        self,
        question: str,
        search_result: HybridSearchResult,
        max_contexts: int = 10,
        include_web_answer: bool = True,
        user_openrouter_key: str = None,
        user_model: str = None,
    ) -> SynthesizedAnswer:
        """
        Generate an answer from search results.

        Args:
            question: User question
            search_result: Hybrid search result
            max_contexts: Maximum contexts to use
            include_web_answer: Include web search answer
            user_openrouter_key: User's own OpenRouter API key (optional)
            user_model: User's preferred model (optional)

        Returns:
            SynthesizedAnswer with citations
        """
        import time

        start_time = time.time()

        # Prepare context and build citation mapping
        context_text, citations = self._prepare_context(search_result.contexts[:max_contexts])

        if not context_text.strip():
            # If no context, try to answer generally but with a disclaimer
            try:
                response = await self.llm.generate(
                    prompt=f"Answer the following user question. Note that no specific document context was found for this query.\n\nUser Question: {question}",
                    system_prompt="You are SAGE, a helpful AI assistant. Answer the user's question. If it's a greeting, respond naturally. If it's a specific question that requires document context you don't have, politely explain that you couldn't find relevant information in the uploaded documents.",
                    temperature=self.temperature,
                    user_openrouter_key=user_openrouter_key,
                    model=user_model,
                )
                return SynthesizedAnswer(
                    question=question,
                    answer=response.content,
                    confidence=0.1,
                    context_used=0,
                    model=response.model,
                )
            except Exception as e:
                logger.error(f"General answer synthesis failed: {e}")
                return SynthesizedAnswer(
                    question=question,
                    answer="I couldn't find relevant information in your documents and encountered an error trying to answer generally.",
                    confidence=0.0,
                    context_used=0,
                )

        # Format prompt
        system_prompt, user_prompt = format_rag_prompt(context_text, question)

        # Generate answer
        try:
            response = await self.llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
                temperature=self.temperature,
                user_openrouter_key=user_openrouter_key,
                model=user_model,
            )

            # Extract used citations from answer
            used_citations = self._extract_used_citations(response.content, citations)

            # Calculate confidence based on citation count and source diversity
            confidence = self._calculate_confidence(used_citations, search_result)

            generation_time = (time.time() - start_time) * 1000

            return SynthesizedAnswer(
                question=question,
                answer=response.content,
                citations=used_citations,
                confidence=confidence,
                model=response.model,
                generation_time_ms=generation_time,
                context_used=len(search_result.contexts[:max_contexts]),
                web_answer=search_result.web_answer if include_web_answer else None,
            )

        except Exception as e:
            logger.error(f"Answer synthesis failed: {e}")
            return SynthesizedAnswer(
                question=question,
                answer=f"I encountered an error generating the answer: {str(e)}",
                confidence=0.0,
            )

    def _prepare_context(self, contexts: list[RetrievedContext]) -> tuple[str, list[Citation]]:
        """
        Prepare context text with citation markers.

        Returns:
            Tuple of (formatted_context, citation_list)
        """
        context_parts = []
        citations = []

        for i, ctx in enumerate(contexts):
            index = i + 1

            # Build source label
            source_label = f"[{index}]"
            if ctx.source == RetrievalSource.WEB and ctx.url:
                source_label += (
                    f" (Web: {ctx.url[:40]}...)" if len(ctx.url) > 40 else f" (Web: {ctx.url})"
                )
            elif ctx.page_number:
                source_label += f" (Page {ctx.page_number})"
            elif ctx.timestamp_start is not None:
                minutes = int(ctx.timestamp_start // 60)
                seconds = int(ctx.timestamp_start % 60)
                source_label += f" (Time: {minutes}:{seconds:02d})"

            context_parts.append(f"{source_label}:\n{ctx.content}")

            # Create citation
            citation = Citation(
                index=index,
                source_type=ctx.source.value,
                content_snippet=ctx.content[:200],
                document_id=ctx.document_id,
                chunk_id=ctx.chunk_id,
                page_number=ctx.page_number,
                timestamp_start=ctx.timestamp_start,
                timestamp_end=ctx.timestamp_end,
                url=ctx.url,
                metadata=ctx.metadata,
            )
            citations.append(citation)

        return "\n\n".join(context_parts), citations

    def _extract_used_citations(self, answer: str, all_citations: list[Citation]) -> list[Citation]:
        """
        Extract citations that were actually used in the answer.

        Args:
            answer: Generated answer text
            all_citations: All available citations

        Returns:
            List of used citations
        """
        # Find citation markers in answer
        citation_pattern = r"\[(\d+)\]"
        used_indices = set()

        for match in re.finditer(citation_pattern, answer):
            try:
                index = int(match.group(1))
                used_indices.add(index)
            except ValueError:
                continue

        # Filter to used citations
        used_citations = [c for c in all_citations if c.index in used_indices]

        return used_citations

    def _calculate_confidence(
        self, used_citations: list[Citation], search_result: HybridSearchResult
    ) -> float:
        """
        Calculate confidence score for the answer.

        Args:
            used_citations: Citations used in answer
            search_result: Original search result

        Returns:
            Confidence score (0-1)
        """
        if not used_citations:
            return 0.3  # Low confidence if no citations

        # Factors for confidence
        citation_factor = min(len(used_citations) / 3, 1.0)  # More citations = higher confidence

        # Source diversity
        source_types = set(c.source_type for c in used_citations)
        diversity_factor = len(source_types) / 3  # Up to 3 source types

        # Average context scores
        if search_result.contexts:
            avg_score = sum(c.score for c in search_result.contexts[: len(used_citations)]) / len(
                used_citations
            )
        else:
            avg_score = 0.5

        # Combine factors
        confidence = citation_factor * 0.3 + diversity_factor * 0.2 + avg_score * 0.5
        return min(confidence, 1.0)

    async def synthesize_streaming(
        self, question: str, search_result: HybridSearchResult, max_contexts: int = 10
    ):
        """
        Generate answer with streaming output.

        Args:
            question: User question
            search_result: Hybrid search result
            max_contexts: Maximum contexts to use

        Yields:
            Answer text chunks
        """
        context_text, citations = self._prepare_context(search_result.contexts[:max_contexts])

        if not context_text.strip():
            async for chunk in self.llm.generate_stream(
                prompt=f"Answer the following user question. Note that no specific document context was found for this query.\n\nUser Question: {question}",
                system_prompt="You are SAGE, a helpful AI assistant. Answer the user's question. If it's a greeting, respond naturally. If it's a specific question that requires document context you don't have, politely explain that you couldn't find relevant information in the uploaded documents.",
                temperature=self.temperature,
            ):
                yield chunk
            return

        system_prompt, user_prompt = format_rag_prompt(context_text, question)

        async for chunk in self.llm.generate_stream(
            prompt=user_prompt,
            system_prompt=system_prompt,
            temperature=self.temperature,
        ):
            yield chunk


# Default instance
synthesizer = AnswerSynthesizer()
