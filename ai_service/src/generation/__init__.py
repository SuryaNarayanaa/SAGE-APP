"""
SAGE Generation Module.
LLM client, prompts, answer synthesis, conversations, and summarization.
"""

from .conversation import (
    Conversation,
    ConversationManager,
    Message,
    conversation_manager,
)
from .gemini_client import (
    GeminiClient,
    gemini_client,
)
from .llm_client import (
    LLMClient,
    LLMResponse,
    llm_client,
)
from .openrouter_client import (
    OPENROUTER_MODELS,
    OpenRouterClient,
    openrouter_client,
)
from .prompts import (
    RAG_SYSTEM_PROMPT,
    format_rag_prompt,
)
from .summarization import (
    DocumentSummarizer,
    DocumentSummary,
    document_summarizer,
)
from .synthesizer import (
    AnswerSynthesizer,
    Citation,
    SynthesizedAnswer,
    synthesizer,
)

__all__ = [
    # LLM Client
    "LLMResponse",
    "LLMClient",
    "llm_client",
    # Gemini Client
    "GeminiClient",
    "gemini_client",
    # OpenRouter Client
    "OpenRouterClient",
    "openrouter_client",
    "OPENROUTER_MODELS",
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
