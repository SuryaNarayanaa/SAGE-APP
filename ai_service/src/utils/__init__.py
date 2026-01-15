"""
SAGE Utils Module.
Utility functions for caching, resilience, and error handling.
"""

from .cache import (
    CacheEntry,
    LRUCache,
    EmbeddingCache,
    QueryCache,
    AnswerCache,
    CacheManager,
    cache_manager,
)
from .resilience import (
    CircuitState,
    RetryConfig,
    CircuitBreakerConfig,
    CircuitBreaker,
    CircuitOpenError,
    retry_async,
    with_retry,
    with_circuit_breaker,
    neo4j_circuit,
    ollama_circuit,
    convex_circuit,
    DEFAULT_RETRY,
    NETWORK_RETRY,
    LLM_RETRY,
    ErrorClassifier,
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
