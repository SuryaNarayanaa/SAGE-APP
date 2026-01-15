"""
Conversation management for multi-turn chat with context.
Maintains chat history and provides context-aware responses.
"""

import asyncio
from typing import Optional, AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict
import logging
import uuid

from ..generation.llm_client import LLMClient, llm_client
from ..retrieval.hybrid_retriever import HybridRetriever, hybrid_retriever, HybridSearchResult
from ..generation.synthesizer import AnswerSynthesizer, synthesizer, SynthesizedAnswer


logger = logging.getLogger(__name__)


@dataclass
class Message:
    """A single message in a conversation."""

    id: str
    role: str  # 'user', 'assistant', 'system'
    content: str
    created_at: datetime = field(default_factory=datetime.now)

    # Optional metadata
    citations: list = field(default_factory=list)
    search_results: Optional[dict] = None
    confidence: float = 0.0

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "created_at": self.created_at.isoformat(),
            "citations": self.citations,
            "confidence": self.confidence,
        }

    def to_llm_message(self) -> dict:
        """Convert to LLM message format."""
        return {"role": self.role, "content": self.content}


@dataclass
class Conversation:
    """A conversation session with message history."""

    id: str
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    # Messages
    messages: list[Message] = field(default_factory=list)

    # Context
    system_prompt: Optional[str] = None
    document_ids: list[str] = field(default_factory=list)

    # Settings
    max_history: int = 20

    # Metadata
    title: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def add_message(self, role: str, content: str, **kwargs) -> Message:
        """Add a message to the conversation."""
        message = Message(id=str(uuid.uuid4()), role=role, content=content, **kwargs)
        self.messages.append(message)
        self.updated_at = datetime.now()

        # Trim history if needed
        if len(self.messages) > self.max_history:
            # Keep system message if present, then recent messages
            if self.messages and self.messages[0].role == "system":
                self.messages = [self.messages[0]] + self.messages[-(self.max_history - 1) :]
            else:
                self.messages = self.messages[-self.max_history :]

        return message

    def get_history_for_llm(self, include_system: bool = True) -> list[dict]:
        """Get message history formatted for LLM."""
        messages = []

        if include_system and self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})

        for msg in self.messages:
            if msg.role != "system":
                messages.append(msg.to_llm_message())

        return messages

    def get_context_summary(self, max_tokens: int = 1000) -> str:
        """Get a summary of conversation context."""
        # Simple approach: concatenate recent messages
        context_parts = []
        char_count = 0
        max_chars = max_tokens * 4  # Rough estimate

        for msg in reversed(self.messages[-5:]):
            msg_text = f"{msg.role}: {msg.content}"
            if char_count + len(msg_text) > max_chars:
                break
            context_parts.insert(0, msg_text)
            char_count += len(msg_text)

        return "\n".join(context_parts)

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "id": self.id,
            "title": self.title,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "message_count": len(self.messages),
            "messages": [m.to_dict() for m in self.messages[-10:]],  # Last 10
            "document_ids": self.document_ids,
        }


# System prompt for conversational RAG
CONVERSATIONAL_SYSTEM_PROMPT = """You are SAGE, a knowledgeable AI assistant that answers questions based on provided context and conversation history.

Your responsibilities:
1. Answer questions accurately using the provided context
2. Maintain conversation continuity and reference previous exchanges when relevant
3. Include citation markers [1], [2], etc. to reference specific sources
4. If the context doesn't contain enough information, say so clearly
5. Be helpful and provide follow-up suggestions when appropriate

Important rules:
- NEVER make up information not in the context
- Always cite your sources using [1], [2] markers
- Consider the conversation history for context and follow-up questions
- Ask clarifying questions if the query is ambiguous"""


class ConversationManager:
    """
    Manages conversation sessions with context-aware RAG.
    Provides multi-turn chat with document retrieval.
    """

    def __init__(
        self,
        llm: LLMClient = None,
        retriever: HybridRetriever = None,
        synthesizer_instance: AnswerSynthesizer = None,
        max_conversations: int = 1000,
    ):
        """
        Initialize conversation manager.

        Args:
            llm: LLM client
            retriever: Hybrid retriever
            synthesizer_instance: Answer synthesizer
            max_conversations: Maximum active conversations
        """
        self.llm = llm or llm_client
        self.retriever = retriever or hybrid_retriever
        self.synthesizer = synthesizer_instance or synthesizer
        self.max_conversations = max_conversations

        self._conversations: dict[str, Conversation] = {}
        self._user_conversations: dict[str, list[str]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def create_conversation(
        self,
        user_id: Optional[str] = None,
        document_ids: list[str] = None,
        title: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> Conversation:
        """
        Create a new conversation.

        Args:
            user_id: Optional user identifier
            document_ids: Optional document filter
            title: Conversation title
            system_prompt: Custom system prompt

        Returns:
            New Conversation
        """
        conv_id = str(uuid.uuid4())

        conversation = Conversation(
            id=conv_id,
            document_ids=document_ids or [],
            title=title,
            system_prompt=system_prompt or CONVERSATIONAL_SYSTEM_PROMPT,
        )

        async with self._lock:
            # Evict old conversations if needed
            if len(self._conversations) >= self.max_conversations:
                await self._evict_oldest()

            self._conversations[conv_id] = conversation
            if user_id:
                self._user_conversations[user_id].append(conv_id)

        logger.info(f"Created conversation {conv_id}")
        return conversation

    async def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        """Get a conversation by ID."""
        return self._conversations.get(conversation_id)

    async def get_user_conversations(self, user_id: str) -> list[Conversation]:
        """Get all conversations for a user."""
        conv_ids = self._user_conversations.get(user_id, [])
        return [self._conversations[cid] for cid in conv_ids if cid in self._conversations]

    async def chat(
        self,
        conversation_id: str,
        message: str,
        use_web_search: bool = True,
        max_contexts: int = 10,
    ) -> Message:
        """
        Send a message and get a response.

        Args:
            conversation_id: Conversation ID
            message: User message
            use_web_search: Include web search
            max_contexts: Maximum context chunks

        Returns:
            Assistant message with response
        """
        conversation = self._conversations.get(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation not found: {conversation_id}")

        # Add user message
        user_message = conversation.add_message("user", message)

        try:
            # Enhance query with conversation context
            enhanced_query = self._enhance_query_with_context(message, conversation)

            # Perform retrieval
            search_result = await self.retriever.search(
                query=enhanced_query,
                use_vector=True,
                use_graph=True,
                use_web=use_web_search,
                document_ids=conversation.document_ids or None,
                top_k=max_contexts,
            )

            # Generate response with history context
            answer = await self._generate_with_history(
                conversation=conversation,
                current_question=message,
                search_result=search_result,
                max_contexts=max_contexts,
            )

            # Add assistant message
            assistant_message = conversation.add_message(
                "assistant",
                answer.answer,
                citations=[c.to_dict() for c in answer.citations],
                confidence=answer.confidence,
            )

            # Update title if first exchange
            if len(conversation.messages) == 2 and not conversation.title:
                conversation.title = message[:50] + "..." if len(message) > 50 else message

            return assistant_message

        except Exception as e:
            logger.error(f"Chat failed: {e}")
            error_message = conversation.add_message(
                "assistant", f"I apologize, but I encountered an error: {str(e)}"
            )
            return error_message

    async def chat_stream(
        self,
        conversation_id: str,
        message: str,
        use_web_search: bool = True,
        max_contexts: int = 10,
    ) -> AsyncIterator[str]:
        """
        Stream a chat response.

        Args:
            conversation_id: Conversation ID
            message: User message
            use_web_search: Include web search
            max_contexts: Maximum contexts

        Yields:
            Response text chunks
        """
        conversation = self._conversations.get(conversation_id)
        if not conversation:
            yield "Error: Conversation not found"
            return

        # Add user message
        conversation.add_message("user", message)

        # Enhance query
        enhanced_query = self._enhance_query_with_context(message, conversation)

        # Perform retrieval
        search_result = await self.retriever.search(
            query=enhanced_query,
            use_vector=True,
            use_graph=True,
            use_web=use_web_search,
            document_ids=conversation.document_ids or None,
            top_k=max_contexts,
        )

        # Stream response
        full_response = ""
        async for chunk in self.synthesizer.synthesize_streaming(
            question=message, search_result=search_result, max_contexts=max_contexts
        ):
            full_response += chunk
            yield chunk

        # Save complete response
        conversation.add_message("assistant", full_response)

    def _enhance_query_with_context(self, query: str, conversation: Conversation) -> str:
        """
        Enhance query with conversation context for better retrieval.

        Args:
            query: Current user query
            conversation: Conversation with history

        Returns:
            Enhanced query
        """
        if len(conversation.messages) < 2:
            return query

        # Check for pronouns or references that need resolution
        reference_words = ["it", "this", "that", "they", "them", "these", "those", "he", "she"]
        query_lower = query.lower()

        has_reference = any(
            f" {word} " in f" {query_lower} " or query_lower.startswith(f"{word} ")
            for word in reference_words
        )

        if has_reference:
            # Include recent context
            recent_context = conversation.get_context_summary(max_tokens=200)
            enhanced = f"Context: {recent_context}\n\nCurrent question: {query}"
            return enhanced

        return query

    async def _generate_with_history(
        self,
        conversation: Conversation,
        current_question: str,
        search_result: HybridSearchResult,
        max_contexts: int,
    ) -> SynthesizedAnswer:
        """
        Generate answer with conversation history context.

        Args:
            conversation: Current conversation
            current_question: Current question
            search_result: Search results
            max_contexts: Maximum contexts

        Returns:
            Synthesized answer
        """
        # Build context with history
        history_context = ""
        if len(conversation.messages) > 1:
            history_messages = conversation.messages[-4:-1]  # Last 2 exchanges
            history_parts = []
            for msg in history_messages:
                if msg.role == "user":
                    history_parts.append(f"User: {msg.content}")
                elif msg.role == "assistant":
                    history_parts.append(f"Assistant: {msg.content[:200]}...")

            if history_parts:
                history_context = "Previous conversation:\n" + "\n".join(history_parts) + "\n\n"

        # Use synthesizer with modified context
        return await self.synthesizer.synthesize(
            question=current_question, search_result=search_result, max_contexts=max_contexts
        )

    async def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation."""
        async with self._lock:
            if conversation_id in self._conversations:
                conversation = self._conversations.pop(conversation_id)

                # Remove from user mapping
                for user_id, conv_ids in self._user_conversations.items():
                    if conversation_id in conv_ids:
                        conv_ids.remove(conversation_id)

                logger.info(f"Deleted conversation {conversation_id}")
                return True
            return False

    async def _evict_oldest(self):
        """Evict oldest conversations when at capacity."""
        if not self._conversations:
            return

        # Sort by updated_at and remove oldest 10%
        sorted_convs = sorted(self._conversations.items(), key=lambda x: x[1].updated_at)

        num_to_evict = max(1, len(sorted_convs) // 10)
        for conv_id, _ in sorted_convs[:num_to_evict]:
            await self.delete_conversation(conv_id)


# Singleton instance
conversation_manager = ConversationManager()
