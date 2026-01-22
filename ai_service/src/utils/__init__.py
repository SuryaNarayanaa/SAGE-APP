"""
SAGE Utils Module.
Utility functions for caching, resilience, and error handling.
"""

from .cache import (
    AnswerCache,
    CacheEntry,
    CacheManager,
    EmbeddingCache,
    LRUCache,
    QueryCache,
    cache_manager,
)
from .resilience import (
    DEFAULT_RETRY,
    LLM_RETRY,
    NETWORK_RETRY,
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitOpenError,
    CircuitState,
    ErrorClassifier,
    RetryConfig,
    convex_circuit,
    neo4j_circuit,
    ollama_circuit,
    retry_async,
    with_circuit_breaker,
    with_retry,
)

__all__ = [
    # Cache
    "CacheEntry",
    "LRUCache",
    "EmbeddingCache",
    "QueryCache",
    "AnswerCache",
    "CacheManager",
    "cache_manager",
    # Resilience
    "CircuitState",
    "RetryConfig",
    "CircuitBreakerConfig",
    "CircuitBreaker",
    "CircuitOpenError",
    "retry_async",
    "with_retry",
    "with_circuit_breaker",
    "neo4j_circuit",
    "ollama_circuit",
    "convex_circuit",
    "DEFAULT_RETRY",
    "NETWORK_RETRY",
    "LLM_RETRY",
    "ErrorClassifier",
]
