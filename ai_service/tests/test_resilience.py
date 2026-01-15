"""
Unit tests for the resilience utilities (retry, circuit breaker).
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock


class TestRetryConfig:
    """Tests for RetryConfig class."""

    def test_default_config(self):
        """Test default retry configuration."""
        from src.utils.resilience import RetryConfig

        config = RetryConfig()
        assert config.max_attempts == 3
        assert config.base_delay == 1.0
        assert config.max_delay == 60.0
        assert config.exponential_base == 2.0
        assert config.jitter is True

    def test_delay_calculation(self):
        """Test exponential backoff delay calculation."""
        from src.utils.resilience import RetryConfig

        config = RetryConfig(base_delay=1.0, exponential_base=2.0, jitter=False)

        assert config.get_delay(1) == 1.0
        assert config.get_delay(2) == 2.0
        assert config.get_delay(3) == 4.0
        assert config.get_delay(4) == 8.0

    def test_max_delay_cap(self):
        """Test that delay is capped at max_delay."""
        from src.utils.resilience import RetryConfig

        config = RetryConfig(base_delay=10.0, max_delay=30.0, jitter=False)

        assert config.get_delay(5) == 30.0  # Would be 160 without cap


class TestRetryAsync:
    """Tests for retry_async function."""

    @pytest.mark.asyncio
    async def test_success_first_attempt(self):
        """Test successful function on first attempt."""
        from src.utils.resilience import retry_async, RetryConfig

        mock_func = AsyncMock(return_value="success")

        result = await retry_async(mock_func, config=RetryConfig(max_attempts=3))

        assert result == "success"
        assert mock_func.call_count == 1

    @pytest.mark.asyncio
    async def test_success_after_retries(self):
        """Test function succeeds after some retries."""
        from src.utils.resilience import retry_async, RetryConfig

        call_count = 0

        async def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("Connection failed")
            return "success"

        config = RetryConfig(max_attempts=5, base_delay=0.01)
        result = await retry_async(flaky_func, config=config)

        assert result == "success"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_all_retries_fail(self):
        """Test that exception is raised after all retries fail."""
        from src.utils.resilience import retry_async, RetryConfig

        async def always_fails():
            raise ValueError("Always fails")

        config = RetryConfig(max_attempts=3, base_delay=0.01)

        with pytest.raises(ValueError, match="Always fails"):
            await retry_async(always_fails, config=config)

    @pytest.mark.asyncio
    async def test_fatal_exception_not_retried(self):
        """Test that fatal exceptions are not retried."""
        from src.utils.resilience import retry_async, RetryConfig

        call_count = 0

        async def raises_fatal():
            nonlocal call_count
            call_count += 1
            raise KeyError("Fatal error")

        config = RetryConfig(
            max_attempts=5,
            fatal_exceptions=(KeyError,),
            base_delay=0.01,
        )

        with pytest.raises(KeyError):
            await retry_async(raises_fatal, config=config)

        assert call_count == 1  # Only one attempt

    @pytest.mark.asyncio
    async def test_on_retry_callback(self):
        """Test on_retry callback is called."""
        from src.utils.resilience import retry_async, RetryConfig

        retries = []

        async def on_retry(attempt, exc):
            retries.append((attempt, str(exc)))

        async def flaky():
            if len(retries) < 2:
                raise RuntimeError("Temporary failure")
            return "success"

        config = RetryConfig(max_attempts=5, base_delay=0.01)
        await retry_async(flaky, config=config, on_retry=on_retry)

        assert len(retries) == 2
        assert retries[0][0] == 1
        assert retries[1][0] == 2


class TestCircuitBreaker:
    """Tests for CircuitBreaker class."""

    @pytest.fixture
    def circuit(self):
        """Create a test circuit breaker."""
        from src.utils.resilience import CircuitBreaker, CircuitBreakerConfig

        config = CircuitBreakerConfig(
            failure_threshold=3,
            success_threshold=2,
            timeout=0.5,  # Short timeout for testing
        )
        return CircuitBreaker("test", config)

    @pytest.mark.asyncio
    async def test_initial_state_closed(self, circuit):
        """Test circuit starts in closed state."""
        from src.utils.resilience import CircuitState

        assert circuit.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_successful_call(self, circuit):
        """Test successful call through circuit."""

        async def success_func():
            return "result"

        result = await circuit.call(success_func)

        assert result == "result"
        assert circuit.failure_count == 0

    @pytest.mark.asyncio
    async def test_opens_after_failures(self, circuit):
        """Test circuit opens after threshold failures."""
        from src.utils.resilience import CircuitState, CircuitOpenError

        async def failing_func():
            raise RuntimeError("Service unavailable")

        # Fail 3 times (threshold)
        for _ in range(3):
            with pytest.raises(RuntimeError):
                await circuit.call(failing_func)

        assert circuit.state == CircuitState.OPEN

        # Next call should be rejected
        with pytest.raises(CircuitOpenError):
            await circuit.call(failing_func)

    @pytest.mark.asyncio
    async def test_half_open_after_timeout(self, circuit):
        """Test circuit transitions to half-open after timeout."""
        from src.utils.resilience import CircuitState

        async def failing_func():
            raise RuntimeError("Fail")

        # Open the circuit
        for _ in range(3):
            with pytest.raises(RuntimeError):
                await circuit.call(failing_func)

        assert circuit.state == CircuitState.OPEN

        # Wait for timeout
        await asyncio.sleep(0.6)

        # Next call should be allowed (half-open)
        async def success_func():
            return "success"

        result = await circuit.call(success_func)
        assert result == "success"
        assert circuit.state == CircuitState.HALF_OPEN

    @pytest.mark.asyncio
    async def test_closes_after_successes(self, circuit):
        """Test circuit closes after success threshold in half-open."""
        from src.utils.resilience import CircuitState

        async def failing_func():
            raise RuntimeError("Fail")

        async def success_func():
            return "success"

        # Open the circuit
        for _ in range(3):
            with pytest.raises(RuntimeError):
                await circuit.call(failing_func)

        # Wait for timeout
        await asyncio.sleep(0.6)

        # Succeed twice (threshold)
        await circuit.call(success_func)
        await circuit.call(success_func)

        assert circuit.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_reopens_on_failure_in_half_open(self, circuit):
        """Test circuit reopens if failure occurs in half-open."""
        from src.utils.resilience import CircuitState

        call_count = 0

        async def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count <= 3:  # First 3 fail, then succeed, then fail again
                raise RuntimeError("Fail")
            if call_count == 5:  # Fail in half-open
                raise RuntimeError("Fail again")
            return "success"

        # Open the circuit
        for _ in range(3):
            with pytest.raises(RuntimeError):
                await circuit.call(flaky_func)

        assert circuit.state == CircuitState.OPEN

        # Wait for timeout
        await asyncio.sleep(0.6)

        # Succeed once (half-open)
        await circuit.call(flaky_func)
        assert circuit.state == CircuitState.HALF_OPEN

        # Fail in half-open
        with pytest.raises(RuntimeError):
            await circuit.call(flaky_func)

        assert circuit.state == CircuitState.OPEN

    def test_reset(self, circuit):
        """Test manual reset of circuit."""
        from src.utils.resilience import CircuitState

        circuit.failure_count = 5
        circuit.state = CircuitState.OPEN

        circuit.reset()

        assert circuit.state == CircuitState.CLOSED
        assert circuit.failure_count == 0


class TestErrorClassifier:
    """Tests for ErrorClassifier class."""

    def test_retryable_errors(self):
        """Test classification of retryable errors."""
        from src.utils.resilience import ErrorClassifier

        assert ErrorClassifier.is_retryable(ConnectionError("Connection refused"))
        assert ErrorClassifier.is_retryable(TimeoutError("Request timeout"))
        assert ErrorClassifier.is_retryable(Exception("Service temporarily unavailable"))
        assert ErrorClassifier.is_retryable(Exception("Rate limit exceeded"))

    def test_fatal_errors(self):
        """Test classification of non-retryable errors."""
        from src.utils.resilience import ErrorClassifier

        assert not ErrorClassifier.is_retryable(Exception("Resource not found"))
        assert not ErrorClassifier.is_retryable(Exception("Invalid request"))
        assert not ErrorClassifier.is_retryable(Exception("Unauthorized access"))

    def test_error_categories(self):
        """Test error categorization."""
        from src.utils.resilience import ErrorClassifier

        assert ErrorClassifier.get_error_category(ConnectionError("Network error")) == "network"
        assert ErrorClassifier.get_error_category(TimeoutError("Timeout")) == "timeout"
        assert ErrorClassifier.get_error_category(MemoryError("Out of memory")) == "resource"
        assert ErrorClassifier.get_error_category(PermissionError("Auth failed")) == "auth"
        assert ErrorClassifier.get_error_category(Exception("Rate limit")) == "rate_limit"
        assert ErrorClassifier.get_error_category(Exception("Unknown")) == "unknown"
