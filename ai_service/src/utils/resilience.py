"""
Robust error handling, retry logic, and circuit breaker pattern.
Provides resilient execution for external service calls.
"""

import asyncio
import logging
import random
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from functools import wraps
from typing import Callable, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class CircuitState(str, Enum):
    """Circuit breaker states."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject calls
    HALF_OPEN = "half_open"  # Testing if service recovered


@dataclass
class RetryConfig:
    """Configuration for retry behavior."""

    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 60.0
    exponential_base: float = 2.0
    jitter: bool = True

    # Exceptions to retry on
    retry_exceptions: tuple = (Exception,)

    # Exceptions to NOT retry on
    fatal_exceptions: tuple = ()

    def get_delay(self, attempt: int) -> float:
        """Calculate delay for given attempt number."""
        delay = min(self.base_delay * (self.exponential_base ** (attempt - 1)), self.max_delay)
        if self.jitter:
            delay = delay * (0.5 + random.random())
        return delay


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker."""

    failure_threshold: int = 5
    success_threshold: int = 2
    timeout: float = 30.0  # Seconds before trying again

    # Exceptions that trip the breaker
    trip_exceptions: tuple = (Exception,)


class CircuitBreaker:
    """
    Circuit breaker pattern implementation.
    Prevents cascading failures when external services are down.
    """

    def __init__(self, name: str, config: CircuitBreakerConfig = None):
        """
        Initialize circuit breaker.

        Args:
            name: Name of the circuit (for logging)
            config: Circuit breaker configuration
        """
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[datetime] = None
        self._lock = asyncio.Lock()

    async def call(self, func: Callable[..., T], *args, **kwargs) -> T:
        """
        Execute function through the circuit breaker.

        Args:
            func: Async function to call
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Function result

        Raises:
            CircuitOpenError: If circuit is open
            Original exception: If function fails
        """
        async with self._lock:
            await self._check_state()

        if self.state == CircuitState.OPEN:
            raise CircuitOpenError(f"Circuit {self.name} is open")

        try:
            result = await func(*args, **kwargs)
            await self._on_success()
            return result

        except self.config.trip_exceptions:
            await self._on_failure()
            raise

    async def _check_state(self):
        """Check and potentially update circuit state."""
        if self.state == CircuitState.OPEN:
            if self.last_failure_time:
                elapsed = (datetime.now() - self.last_failure_time).total_seconds()
                if elapsed >= self.config.timeout:
                    logger.info(f"Circuit {self.name} transitioning to half-open")
                    self.state = CircuitState.HALF_OPEN
                    self.success_count = 0

    async def _on_success(self):
        """Handle successful call."""
        async with self._lock:
            if self.state == CircuitState.HALF_OPEN:
                self.success_count += 1
                if self.success_count >= self.config.success_threshold:
                    logger.info(f"Circuit {self.name} closed after recovery")
                    self.state = CircuitState.CLOSED
                    self.failure_count = 0
            elif self.state == CircuitState.CLOSED:
                self.failure_count = 0

    async def _on_failure(self):
        """Handle failed call."""
        async with self._lock:
            self.failure_count += 1
            self.last_failure_time = datetime.now()

            if self.state == CircuitState.HALF_OPEN:
                logger.warning(f"Circuit {self.name} reopened after failure in half-open")
                self.state = CircuitState.OPEN
            elif self.failure_count >= self.config.failure_threshold:
                logger.warning(f"Circuit {self.name} opened after {self.failure_count} failures")
                self.state = CircuitState.OPEN

    def reset(self):
        """Reset circuit to closed state."""
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = None


class CircuitOpenError(Exception):
    """Raised when circuit breaker is open."""

    pass


async def retry_async(
    func: Callable[..., T],
    *args,
    config: RetryConfig = None,
    on_retry: Optional[Callable] = None,
    **kwargs,
) -> T:
    """
    Execute async function with retry logic.

    Args:
        func: Async function to call
        *args: Function arguments
        config: Retry configuration
        on_retry: Callback on retry (receives attempt, exception)
        **kwargs: Function keyword arguments

    Returns:
        Function result

    Raises:
        Last exception if all retries fail
    """
    config = config or RetryConfig()
    last_exception = None

    for attempt in range(1, config.max_attempts + 1):
        try:
            return await func(*args, **kwargs)

        except config.fatal_exceptions:
            raise

        except config.retry_exceptions as e:
            last_exception = e

            if attempt == config.max_attempts:
                logger.error(f"All {config.max_attempts} attempts failed: {e}")
                raise

            delay = config.get_delay(attempt)
            logger.warning(f"Attempt {attempt} failed: {e}. Retrying in {delay:.2f}s...")

            if on_retry:
                try:
                    if asyncio.iscoroutinefunction(on_retry):
                        await on_retry(attempt, e)
                    else:
                        on_retry(attempt, e)
                except Exception as callback_error:
                    logger.debug(f"Retry callback failed: {callback_error}")

            await asyncio.sleep(delay)

    raise last_exception


def with_retry(config: RetryConfig = None):
    """
    Decorator to add retry logic to async functions.

    Args:
        config: Retry configuration

    Returns:
        Decorated function
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            return await retry_async(func, *args, config=config, **kwargs)

        return wrapper

    return decorator


def with_circuit_breaker(circuit: CircuitBreaker):
    """
    Decorator to add circuit breaker to async functions.

    Args:
        circuit: Circuit breaker instance

    Returns:
        Decorated function
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            return await circuit.call(func, *args, **kwargs)

        return wrapper

    return decorator


# Pre-configured circuit breakers for common services
neo4j_circuit = CircuitBreaker("neo4j", CircuitBreakerConfig(failure_threshold=3, timeout=30))

ollama_circuit = CircuitBreaker("ollama", CircuitBreakerConfig(failure_threshold=5, timeout=60))

convex_circuit = CircuitBreaker("convex", CircuitBreakerConfig(failure_threshold=3, timeout=30))


# Retry configurations for different scenarios
DEFAULT_RETRY = RetryConfig(max_attempts=3, base_delay=1.0)
NETWORK_RETRY = RetryConfig(max_attempts=5, base_delay=2.0, max_delay=30.0)
LLM_RETRY = RetryConfig(max_attempts=3, base_delay=5.0, max_delay=60.0)


class ErrorClassifier:
    """Classifies errors for appropriate handling."""

    # Errors that should be retried
    RETRYABLE_MESSAGES = [
        "timeout",
        "connection refused",
        "connection reset",
        "temporarily unavailable",
        "rate limit",
        "too many requests",
        "service unavailable",
        "internal server error",
    ]

    # Errors that should not be retried
    FATAL_MESSAGES = [
        "not found",
        "invalid",
        "unauthorized",
        "forbidden",
        "bad request",
        "validation error",
    ]

    @classmethod
    def is_retryable(cls, error: Exception) -> bool:
        """Check if an error should be retried."""
        error_str = str(error).lower()

        for msg in cls.FATAL_MESSAGES:
            if msg in error_str:
                return False

        for msg in cls.RETRYABLE_MESSAGES:
            if msg in error_str:
                return True

        # Default: retry on most exceptions
        return True

    @classmethod
    def get_error_category(cls, error: Exception) -> str:
        """Categorize an error for reporting."""
        error_str = str(error).lower()

        if "connection" in error_str or "network" in error_str:
            return "network"
        elif "timeout" in error_str:
            return "timeout"
        elif "memory" in error_str:
            return "resource"
        elif "permission" in error_str or "auth" in error_str:
            return "auth"
        elif "rate" in error_str or "limit" in error_str:
            return "rate_limit"
        else:
            return "unknown"
