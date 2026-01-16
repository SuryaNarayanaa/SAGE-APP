"""
SAGE Generation Module.
LLM client, prompts, answer synthesis, conversations, and summarization.
"""

from .llm_client import (
    LLMResponse,
    LLMClient,
    llm_client,
)
from .gemini_client import (
    GeminiClient,
    gemini_client,
)
from .prompts import (
    RAG_SYSTEM_PROMPT,
    format_rag_prompt,
)
from .synthesizer import (
    Citation,
    SynthesizedAnswer,
    AnswerSynthesizer,
    synthesizer,
)
from .conversation import (
    Message,
    Conversation,
    ConversationManager,
    conversation_manager,
)
from .summarization import (
    DocumentSummary,
    DocumentSummarizer,
    document_summarizer,
)

__all__ = [
    # LLM Client
    "LLMResponse",
    "LLMClient",
    "llm_client",
    # Gemini Client
    "GeminiClient",
    "gemini_client",
    # Prompts
    "RAG_SYSTEM_PROMPT",
    "format_rag_prompt",
    # Synthesizer
    "Citation",
    "SynthesizedAnswer",
    "AnswerSynthesizer",
    "synthesizer",
    # Conversation
    "Message",
    "Conversation",
    "ConversationManager",
    "conversation_manager",
    # Summarization
    "DocumentSummary",
    "DocumentSummarizer",
    "document_summarizer",
]
