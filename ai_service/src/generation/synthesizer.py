"""
Answer synthesizer that generates cited responses from retrieved context.
Combines retrieval results with LLM generation for RAG.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

from ..retrieval.hybrid_retriever import (
    HybridSearchResult,
    RetrievalSource,
    RetrievedContext,
)
from ..utils.cache import cache_manager
from .llm_client import LLMClient, llm_client
from .prompts import format_rag_prompt

logger = logging.getLogger(__name__)
ROUGH_CHARS_PER_TOKEN = 4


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
    source_score: float = 0.0
    rerank_score: Optional[float] = None
    source_title: Optional[str] = None
    support_span: Optional[str] = None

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
            "source_score": self.source_score,
            "rerank_score": self.rerank_score,
            "source_title": self.source_title,
            "support_span": self.support_span,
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
    answer_mode: str = "grounded"
    grounded: bool = True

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
            "answer_mode": self.answer_mode,
            "grounded": self.grounded,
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
        strict_grounding: bool = True,
        user_openrouter_key: Optional[str] = None,
        user_model: Optional[str] = None,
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
        cache_model = user_model or getattr(self.llm, "openrouter_model", "default")

        # Prepare context and build citation mapping
        contexts = self._select_contexts(search_result.contexts, max_contexts)
        context_ids = [
            ctx.chunk_id or ctx.url or f"{ctx.source.value}:{idx}"
            for idx, ctx in enumerate(contexts)
        ]
        context_ids.extend(
            [
                f"strict:{strict_grounding}",
                f"include_web_answer:{include_web_answer}",
            ]
        )
        cached = await cache_manager.answers.get(question, context_ids, cache_model)
        if cached:
            return SynthesizedAnswer(
                question=cached["question"],
                answer=cached["answer"],
                citations=[Citation(**citation) for citation in cached.get("citations", [])],
                confidence=cached.get("confidence", 0.0),
                model=cached.get("model", cache_model),
                generation_time_ms=cached.get("generation_time_ms", 0.0),
                context_used=cached.get("context_used", len(contexts)),
                web_answer=cached.get("web_answer"),
                answer_mode=cached.get("answer_mode", "grounded"),
                grounded=cached.get("grounded", True),
            )
        context_text, citations = self._prepare_context(contexts)

        if not context_text.strip():
            if strict_grounding:
                return SynthesizedAnswer(
                    question=question,
                    answer="I couldn't find grounded support for this answer in the indexed workspace sources.",
                    confidence=0.0,
                    context_used=0,
                    answer_mode="no_support",
                    grounded=False,
                    web_answer=search_result.web_answer if include_web_answer else None,
                )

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
                    answer_mode="no_support",
                    grounded=False,
                )
            except Exception as e:
                logger.error(f"General answer synthesis failed: {e}")
                return SynthesizedAnswer(
                    question=question,
                    answer="I couldn't find relevant information in your documents and encountered an error trying to answer generally.",
                    confidence=0.0,
                    context_used=0,
                    answer_mode="no_support",
                    grounded=False,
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
            grounded = bool(used_citations)
            answer_mode = "grounded" if grounded else "partial_grounded"

            # Calculate confidence based on citation count and source diversity
            confidence = self._calculate_confidence(used_citations, search_result)

            generation_time = (time.time() - start_time) * 1000

            synthesized = SynthesizedAnswer(
                question=question,
                answer=response.content,
                citations=used_citations,
                confidence=confidence,
                model=response.model,
                generation_time_ms=generation_time,
                context_used=len(contexts),
                web_answer=search_result.web_answer if include_web_answer else None,
                answer_mode=answer_mode,
                grounded=grounded,
            )
            await cache_manager.answers.set(
                question,
                context_ids,
                synthesized.model or cache_model,
                {
                    "question": synthesized.question,
                    "answer": synthesized.answer,
                    "citations": [citation.__dict__ for citation in synthesized.citations],
                    "confidence": synthesized.confidence,
                    "model": synthesized.model,
                    "generation_time_ms": synthesized.generation_time_ms,
                    "context_used": synthesized.context_used,
                    "web_answer": synthesized.web_answer,
                    "answer_mode": synthesized.answer_mode,
                    "grounded": synthesized.grounded,
                },
            )
            return synthesized

        except Exception as e:
            logger.error(f"Answer synthesis failed: {e}")
            return SynthesizedAnswer(
                question=question,
                answer=f"I encountered an error generating the answer: {str(e)}",
                confidence=0.0,
                answer_mode="no_support",
                grounded=False,
            )

    def _select_contexts(
        self, contexts: list[RetrievedContext], max_contexts: int
    ) -> list[RetrievedContext]:
        """Select contexts under both count and rough token budgets."""
        selected: list[RetrievedContext] = []
        token_budget = self.max_context_tokens
        used_tokens = 0

        for ctx in contexts[:max_contexts]:
            estimated_tokens = max(len(ctx.content) // ROUGH_CHARS_PER_TOKEN, 1)
            if selected and used_tokens + estimated_tokens > token_budget:
                break
            selected.append(ctx)
            used_tokens += estimated_tokens

        return selected

    def _prepare_context(self, contexts: list[RetrievedContext]) -> tuple[str, list[Citation]]:
        """
        Prepare context text with citation markers.

        Returns:
            Tuple of (formatted_context, citation_list)
        """
        workspace_parts = []
        web_parts = []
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

            formatted_context = f"{source_label}:\n{ctx.content}"
            if ctx.source == RetrievalSource.WEB:
                web_parts.append(formatted_context)
            else:
                workspace_parts.append(formatted_context)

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
                source_score=ctx.source_score,
                rerank_score=ctx.rerank_score,
                source_title=ctx.metadata.get("title"),
                support_span=ctx.content[:200],
                metadata=ctx.metadata,
            )
            citations.append(citation)

        grouped_sections = []
        if workspace_parts:
            grouped_sections.append("WORKSPACE SOURCES:\n" + "\n\n".join(workspace_parts))
        if web_parts:
            grouped_sections.append("WEB SOURCES:\n" + "\n\n".join(web_parts))

        return "\n\n".join(grouped_sections), citations

    def _extract_used_citations(self, answer: str, all_citations: list[Citation]) -> list[Citation]:
        """
        Extract citations that were actually used in the answer.

        Args:
            answer: Generated answer text
            all_citations: All available citations

        Returns:
            List of used citations
        """
        citation_pattern = r"\[(\d+)\]"
        answer_sentences = self._split_sentences(answer)
        cited_by_index: dict[int, Citation] = {}

        for sentence in answer_sentences:
            indices = []
            for match in re.finditer(citation_pattern, sentence):
                try:
                    indices.append(int(match.group(1)))
                except ValueError:
                    continue

            if not indices:
                continue

            support_sentence = re.sub(citation_pattern, "", sentence).strip()
            if not support_sentence:
                continue

            for citation in all_citations:
                if citation.index not in indices:
                    continue
                if self._sentence_supported_by_citation(support_sentence, citation):
                    updated = Citation(**citation.__dict__)
                    updated.support_span = support_sentence[:200]
                    cited_by_index[citation.index] = updated

        return [cited_by_index[idx] for idx in sorted(cited_by_index)]

    def _split_sentences(self, text: str) -> list[str]:
        """Split answer text into coarse sentences."""
        parts = re.split(r"(?<=[.!?])\s+", text.strip())
        return [part.strip() for part in parts if part.strip()]

    def _sentence_supported_by_citation(self, sentence: str, citation: Citation) -> bool:
        """Check whether an answer sentence overlaps sufficiently with citation support."""
        sentence_words = {
            word
            for word in re.findall(r"\b\w+\b", sentence.lower())
            if len(word) > 3 and word not in {"that", "this", "with", "from", "have"}
        }
        citation_words = {
            word
            for word in re.findall(r"\b\w+\b", citation.content_snippet.lower())
            if len(word) > 3
        }
        if not sentence_words:
            return True
        overlap = len(sentence_words & citation_words)
        required = max(1, min(3, len(sentence_words) // 2))
        return overlap >= required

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
