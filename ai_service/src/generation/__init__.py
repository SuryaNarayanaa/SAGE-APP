"""
SAGE Generation Module.
LLM client, prompts, answer synthesis, conversations, and summarization.
"""

from .llm_client import (
    LLMResponse,
    LLMClient,
    llm_client,
)
from .prompts import (
    RAG_SYSTEM_PROMPT,
    format_rag_prompt,
)
from .synthesizer import (
    Citation,
    SynthesizedAnswer,
    AnswerSynthesizer,
    answer_synthesizer,
)
from .conversation import (
    Message,
    Conversation,
    ConversationManager,
    conversation_manager,
)
from .summarization import (
    SummaryResult,
    DocumentSummarizer,
    document_summarizer,
)

__all__ = [
    # LLM Client
    "LLMResponse",
    "LLMClient",
    "llm_client",
    # Prompts
    "RAG_SYSTEM_PROMPT",
    "format_rag_prompt",
    # Synthesizer
    "Citation",
    "SynthesizedAnswer",
    "AnswerSynthesizer",
    "answer_synthesizer",
    # Conversation
    "Message",
    "Conversation",
    "ConversationManager",
    "conversation_manager",
    # Summarization
    "SummaryResult",
    "DocumentSummarizer",
    "document_summarizer",
]
