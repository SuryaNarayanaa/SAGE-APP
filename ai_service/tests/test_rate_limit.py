"""
Unit tests for rate limiting middleware.
"""

import pytest
import asyncio
import time
from unittest.mock import AsyncMock, MagicMock


class TestTokenBucket:
    """Tests for TokenBucket class."""

    @pytest.fixture
    def bucket(self):
        """Create a test token bucket."""
        from src.middleware.rate_limit import TokenBucket

        return TokenBucket(capacity=10, refill_rate=1.0)  # 1 token per second

    @pytest.mark.asyncio
    async def test_initial_tokens(self, bucket):
        """Test bucket starts with full capacity."""
        assert bucket.available_tokens == 10

    @pytest.mark.asyncio
    async def test_acquire_tokens(self, bucket):
        """Test acquiring tokens."""
        result = await bucket.acquire(5)
        assert result is True
        assert bucket.available_tokens == pytest.approx(5, abs=0.1)

    @pytest.mark.asyncio
    async def test_acquire_too_many(self, bucket):
        """Test acquiring more tokens than available."""
        await bucket.acquire(8)
        result = await bucket.acquire(5)  # Only ~2 available
        assert result is False

    @pytest.mark.asyncio
    async def test_token_refill(self, bucket):
        """Test tokens refill over time."""
        await bucket.acquire(10)  # Empty the bucket
        assert bucket.available_tokens < 1

        await asyncio.sleep(2)  # Wait for refill

        # Should have refilled ~2 tokens
        assert bucket.available_tokens >= 1.5


class TestRateLimiter:
    """Tests for RateLimiter class."""

    @pytest.fixture
    def limiter(self):
        """Create a test rate limiter."""
        from src.middleware.rate_limit import RateLimiter, RateLimitConfig

        config = RateLimitConfig(
            requests_per_minute=60,
            burst_size=5,
            endpoint_limits={"/slow": 10},
        )
        return RateLimiter(config)

    @pytest.fixture
    def mock_request(self):
        """Create a mock request."""
        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        request.url = MagicMock()
        request.url.path = "/api/test"
        request.headers = {}
        return request

    @pytest.mark.asyncio
    async def test_allows_normal_request(self, limiter, mock_request):
        """Test that normal requests are allowed."""
        allowed, info = await limiter.check_rate_limit(mock_request)
        assert allowed is True
        assert info["remaining"] >= 0

    @pytest.mark.asyncio
    async def test_blocks_after_burst(self, limiter, mock_request):
        """Test that requests are blocked after burst limit."""
        # Use up the burst
        for _ in range(5):
            allowed, _ = await limiter.check_rate_limit(mock_request)
            assert allowed is True

        # Next request should be blocked
        allowed, info = await limiter.check_rate_limit(mock_request)
        assert allowed is False
        assert info["remaining"] == 0

    @pytest.mark.asyncio
    async def test_different_clients_separate_buckets(self, limiter):
        """Test that different clients have separate rate limits."""
        request1 = MagicMock()
        request1.client = MagicMock()
        request1.client.host = "192.168.1.1"
        request1.url = MagicMock()
        request1.url.path = "/api/test"
        request1.headers = {}

        request2 = MagicMock()
        request2.client = MagicMock()
        request2.client.host = "192.168.1.2"
        request2.url = MagicMock()
        request2.url.path = "/api/test"
        request2.headers = {}

        # Exhaust client 1's quota
        for _ in range(5):
            await limiter.check_rate_limit(request1)

        # Client 2 should still have quota
        allowed, _ = await limiter.check_rate_limit(request2)
        assert allowed is True

    @pytest.mark.asyncio
    async def test_endpoint_specific_limits(self, limiter):
        """Test that endpoint-specific limits are applied."""
        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        request.url = MagicMock()
        request.url.path = "/slow"  # Has limit of 10/min
        request.headers = {}

        _, info = await limiter.check_rate_limit(request)
        assert info["limit"] == 10  # Endpoint-specific limit

    @pytest.mark.asyncio
    async def test_x_forwarded_for_header(self, limiter):
        """Test that X-Forwarded-For header is used for client ID."""
        request1 = MagicMock()
        request1.client = MagicMock()
        request1.client.host = "10.0.0.1"  # Load balancer
        request1.url = MagicMock()
        request1.url.path = "/api/test"
        request1.headers = {"X-Forwarded-For": "192.168.1.100, 10.0.0.1"}

        request2 = MagicMock()
        request2.client = MagicMock()
        request2.client.host = "10.0.0.1"
        request2.url = MagicMock()
        request2.url.path = "/api/test"
        request2.headers = {"X-Forwarded-For": "192.168.1.200, 10.0.0.1"}

        # Should be treated as different clients
        client_id_1 = limiter._get_client_id(request1)
        client_id_2 = limiter._get_client_id(request2)

        assert client_id_1 == "192.168.1.100"
        assert client_id_2 == "192.168.1.200"

    @pytest.mark.asyncio
    async def test_x_client_id_header(self, limiter):
        """Test that X-Client-ID header takes precedence."""
        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        request.url = MagicMock()
        request.url.path = "/api/test"
        request.headers = {
            "X-Client-ID": "custom-client-123",
            "X-Forwarded-For": "192.168.1.100",
        }

        client_id = limiter._get_client_id(request)
        assert client_id == "custom-client-123"


class TestRateLimitMiddleware:
    """Tests for RateLimitMiddleware class."""

    @pytest.fixture
    def middleware(self):
        """Create test middleware."""
        from src.middleware.rate_limit import RateLimitMiddleware, RateLimiter

        app = AsyncMock()
        return RateLimitMiddleware(app)

    @pytest.fixture
    def mock_request(self):
        """Create a mock request."""
        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        request.url = MagicMock()
        request.url.path = "/api/test"
        request.headers = {}
        return request

    @pytest.mark.asyncio
    async def test_health_endpoint_bypasses_limit(self, middleware, mock_request):
        """Test that health endpoint bypasses rate limiting."""
        mock_request.url.path = "/health"

        call_next = AsyncMock(return_value=MagicMock(headers={}))

        response = await middleware.dispatch(mock_request, call_next)

        call_next.assert_called_once()

    @pytest.mark.asyncio
    async def test_rate_limit_headers_added(self, middleware, mock_request):
        """Test that rate limit headers are added to response."""
        mock_response = MagicMock()
        mock_response.headers = {}
        call_next = AsyncMock(return_value=mock_response)

        response = await middleware.dispatch(mock_request, call_next)

        assert "X-RateLimit-Limit" in response.headers
        assert "X-RateLimit-Remaining" in response.headers
        assert "X-RateLimit-Reset" in response.headers


class TestRateLimitDecorator:
    """Tests for rate_limit decorator."""

    @pytest.mark.asyncio
    async def test_decorator_limits_calls(self):
        """Test that decorator limits function calls."""
        from src.middleware.rate_limit import rate_limit

        call_count = 0

        @rate_limit(requests_per_minute=2)
        async def limited_func(request):
            nonlocal call_count
            call_count += 1
            return "success"

        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "test-host"

        # First two calls should succeed
        await limited_func(request)
        await limited_func(request)

        assert call_count == 2

        # Third call should be rate limited
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await limited_func(request)

        assert exc_info.value.status_code == 429
