"""
FastAPI middleware for rate limiting, request validation, and logging.
Provides API protection and observability.
"""

import asyncio
from typing import Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict
import time
import logging
from functools import wraps

from fastapi import Request, Response, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""

    requests_per_minute: int = 300
    requests_per_hour: int = 10000
    burst_size: int = 100

    # Different limits for different endpoints
    endpoint_limits: dict = field(default_factory=dict)


class TokenBucket:
    """Token bucket for rate limiting."""

    def __init__(
        self,
        capacity: int,
        refill_rate: float,  # Tokens per second
    ):
        """
        Initialize token bucket.

        Args:
            capacity: Maximum tokens (burst size)
            refill_rate: Tokens added per second
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = capacity
        self.last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self, tokens: int = 1) -> bool:
        """
        Try to acquire tokens.

        Args:
            tokens: Number of tokens to acquire

        Returns:
            True if tokens acquired
        """
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self.last_refill

            # Refill tokens
            self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
            self.last_refill = now

            if self.tokens >= tokens:
                self.tokens -= tokens
                return True
            return False

    @property
    def available_tokens(self) -> float:
        """Get current available tokens."""
        now = time.monotonic()
        elapsed = now - self.last_refill
        return min(self.capacity, self.tokens + elapsed * self.refill_rate)


class RateLimiter:
    """
    Rate limiter with per-client tracking.
    Supports multiple rate limit windows.
    """

    def __init__(self, config: RateLimitConfig = None):
        """
        Initialize rate limiter.

        Args:
            config: Rate limit configuration
        """
        self.config = config or RateLimitConfig()
        self._buckets: dict[str, TokenBucket] = {}
        self._request_counts: dict[str, list[datetime]] = defaultdict(list)
        self._lock = asyncio.Lock()

    def _get_client_id(self, request: Request) -> str:
        """Extract client identifier from request."""
        # Try to get from headers first (for authenticated requests)
        client_id = request.headers.get("X-Client-ID")
        if client_id:
            return client_id

        # Fall back to IP address
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()

        return request.client.host if request.client else "unknown"

    def _get_endpoint_limit(self, path: str) -> int:
        """Get rate limit for specific endpoint."""
        for pattern, limit in self.config.endpoint_limits.items():
            if pattern in path:
                return limit
        return self.config.requests_per_minute

    async def check_rate_limit(self, request: Request) -> tuple[bool, dict]:
        """
        Check if request is within rate limits.

        Args:
            request: FastAPI request

        Returns:
            Tuple of (allowed, limit_info)
        """
        client_id = self._get_client_id(request)
        endpoint_limit = self._get_endpoint_limit(request.url.path)

        async with self._lock:
            # Get or create bucket
            if client_id not in self._buckets:
                self._buckets[client_id] = TokenBucket(
                    capacity=self.config.burst_size,
                    refill_rate=endpoint_limit / 60.0,  # Per second
                )

            bucket = self._buckets[client_id]
            allowed = await bucket.acquire()

            limit_info = {
                "limit": endpoint_limit,
                "remaining": int(bucket.available_tokens),
                "reset": int(time.time()) + 60,
            }

            return allowed, limit_info

    async def cleanup(self):
        """Remove old bucket entries."""
        async with self._lock:
            # Simple cleanup: remove buckets that are full (inactive)
            to_remove = [
                client_id
                for client_id, bucket in self._buckets.items()
                if bucket.available_tokens >= bucket.capacity
            ]
            for client_id in to_remove[:100]:  # Limit cleanup per run
                del self._buckets[client_id]


class RateLimitMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for rate limiting."""

    def __init__(self, app, limiter: RateLimiter = None):
        super().__init__(app)
        self.limiter = limiter or RateLimiter()

    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/", "/docs", "/openapi.json"]:
            return await call_next(request)

        allowed, limit_info = await self.limiter.check_rate_limit(request)

        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"error": "Rate limit exceeded", "retry_after": 60},
                headers={
                    "X-RateLimit-Limit": str(limit_info["limit"]),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(limit_info["reset"]),
                    "Retry-After": "60",
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Methods": "*",
                    "Access-Control-Allow-Headers": "*",
                    "Access-Control-Allow-Credentials": "true",
                },
            )

        response = await call_next(request)

        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(limit_info["limit"])
        response.headers["X-RateLimit-Remaining"] = str(limit_info["remaining"])
        response.headers["X-RateLimit-Reset"] = str(limit_info["reset"])

        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for request/response logging."""

    def __init__(self, app, log_body: bool = False):
        super().__init__(app)
        self.log_body = log_body

    async def dispatch(self, request: Request, call_next):
        start_time = time.time()

        # Log request
        logger.info(
            f"Request: {request.method} {request.url.path} "
            f"client={request.client.host if request.client else 'unknown'}"
        )

        try:
            response = await call_next(request)

            # Log response
            duration = (time.time() - start_time) * 1000
            logger.info(
                f"Response: {request.method} {request.url.path} "
                f"status={response.status_code} "
                f"duration={duration:.2f}ms"
            )

            return response

        except Exception as e:
            duration = (time.time() - start_time) * 1000
            logger.error(
                f"Error: {request.method} {request.url.path} "
                f"error={str(e)} "
                f"duration={duration:.2f}ms"
            )
            raise


class RequestValidationMiddleware(BaseHTTPMiddleware):
    """Middleware for request validation."""

    # Maximum request body sizes by content type
    MAX_BODY_SIZES = {
        "application/json": 10 * 1024 * 1024,  # 10 MB
        "multipart/form-data": 100 * 1024 * 1024,  # 100 MB for file uploads
    }

    async def dispatch(self, request: Request, call_next):
        # Check content length
        content_length = request.headers.get("content-length")
        content_type = request.headers.get("content-type", "").split(";")[0]

        if content_length:
            max_size = self.MAX_BODY_SIZES.get(content_type, 1 * 1024 * 1024)
            if int(content_length) > max_size:
                return JSONResponse(
                    status_code=413,
                    content={"error": "Request body too large", "max_size": max_size},
                )

        return await call_next(request)


def rate_limit(requests_per_minute: int = 60, key_func: Optional[Callable] = None):
    """
    Decorator for endpoint-specific rate limiting.

    Args:
        requests_per_minute: Limit for this endpoint
        key_func: Custom function to extract rate limit key

    Returns:
        Decorated function
    """
    # Simple in-memory tracking for decorator-based limiting
    request_times: dict[str, list[float]] = defaultdict(list)
    lock = asyncio.Lock()

    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Find request in args
            request = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break

            if request is None:
                return await func(*args, **kwargs)

            # Get rate limit key
            if key_func:
                key = key_func(request)
            else:
                key = request.client.host if request.client else "unknown"

            async with lock:
                now = time.time()
                cutoff = now - 60

                # Clean old entries
                request_times[key] = [t for t in request_times[key] if t > cutoff]

                if len(request_times[key]) >= requests_per_minute:
                    raise HTTPException(status_code=429, detail="Rate limit exceeded")

                request_times[key].append(now)

            return await func(*args, **kwargs)

        return wrapper

    return decorator


# Default rate limiter
rate_limiter = RateLimiter(
    RateLimitConfig(
        requests_per_minute=300,
        requests_per_hour=10000,
        burst_size=100,
        endpoint_limits={
            "/query/ask": 60,  # More restrictive for LLM calls
            "/ingest/process": 30,  # Limit ingestion
        },
    )
)
