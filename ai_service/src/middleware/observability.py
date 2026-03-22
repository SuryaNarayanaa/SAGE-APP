"""
Production-ready middleware for SAGE AI Service.
Provides structured logging, request ID tracking, metrics collection,
and enhanced observability for all API requests.
"""

import time

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from ..config.logging import (
    LogEvents,
    clear_request_context,
    generate_request_id,
    get_logger,
    set_request_context,
)
from ..config.metrics import API_ERRORS_TOTAL, API_REQUESTS_TOTAL, metrics
from ..services.ingestion_queue import ingestion_queue

logger = get_logger(__name__)


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """
    Comprehensive observability middleware that combines:
    - Request ID generation and tracking
    - Structured logging with request context
    - Prometheus metrics collection
    - Request/response timing

    This middleware should be added early in the middleware stack
    to capture the full request lifecycle.
    """

    # Paths to skip for logging (too noisy)
    SKIP_LOGGING_PATHS = {"/health", "/metrics", "/openapi.json", "/docs", "/redoc"}

    # Paths to skip entirely for metrics (internal endpoints)
    SKIP_METRICS_PATHS = {"/metrics"}

    def __init__(self, app, exclude_paths: set[str] | None = None):
        """
        Initialize the observability middleware.

        Args:
            app: FastAPI application
            exclude_paths: Additional paths to exclude from detailed logging
        """
        super().__init__(app)
        self.exclude_paths = exclude_paths or set()

    async def dispatch(self, request: Request, call_next) -> Response:
        """Process request with observability features."""
        start_time = time.time()
        path = request.url.path
        method = request.method

        # Generate or extract request ID
        request_id = request.headers.get("X-Request-ID") or generate_request_id()

        # Extract user context from headers (set by auth middleware)
        user_id = request.headers.get("X-User-ID")
        workspace_id = request.headers.get("X-Workspace-ID")

        # Set request context for logging
        set_request_context(
            request_id=request_id,
            user_id=user_id,
            workspace_id=workspace_id,
        )

        # Store request ID in request state for access in route handlers
        request.state.request_id = request_id

        # Get client IP
        client_ip = self._get_client_ip(request)

        # Skip detailed logging for noisy paths
        should_log = path not in self.SKIP_LOGGING_PATHS and path not in self.exclude_paths
        should_collect_metrics = path not in self.SKIP_METRICS_PATHS

        if should_log:
            logger.info(
                f"Request started: {method} {path}",
                extra={
                    "event": "request_started",
                    "method": method,
                    "path": path,
                    "client_ip": client_ip,
                    "query_params": dict(request.query_params),
                },
            )

        try:
            # Process request
            response = await call_next(request)

            # Calculate duration
            duration_seconds = time.time() - start_time
            duration_ms = duration_seconds * 1000
            status_code = response.status_code

            # Add standard response headers
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Response-Time-Ms"] = f"{duration_ms:.2f}"

            # Log request completion
            if should_log:
                log_level = (
                    "info" if status_code < 400 else "warning" if status_code < 500 else "error"
                )
                log_method = getattr(logger, log_level)
                log_method(
                    f"Request completed: {method} {path} -> {status_code} ({duration_ms:.2f}ms)",
                    extra=LogEvents.api_request(
                        method=method,
                        path=path,
                        status_code=status_code,
                        duration_ms=duration_ms,
                        client_ip=client_ip,
                    ),
                )

            # Collect metrics
            if should_collect_metrics:
                metrics.record_api_request(
                    method=method,
                    endpoint=self._normalize_path(path),
                    status_code=status_code,
                    duration=duration_seconds,
                )
                if path in {"/api/process", "/api/process-url"}:
                    queue_depth = ingestion_queue.size
                    metrics.update_ingestion_queue(
                        depth=queue_depth, workers=ingestion_queue.active_worker_count
                    )
                    logger.info(
                        "Ingestion queue depth recorded",
                        extra={
                            "event": "ingestion_queue_depth",
                            "queue_depth": queue_depth,
                            "workers": ingestion_queue.active_worker_count,
                        },
                    )

            return response

        except Exception as e:
            # Calculate duration even on error
            duration_seconds = time.time() - start_time
            duration_ms = duration_seconds * 1000

            # Log error
            logger.exception(
                f"Request failed: {method} {path} ({duration_ms:.2f}ms)",
                extra={
                    "event": "request_failed",
                    "method": method,
                    "path": path,
                    "duration_ms": duration_ms,
                    "error_type": type(e).__name__,
                    "error": str(e),
                },
            )

            # Record error metrics
            if should_collect_metrics:
                API_REQUESTS_TOTAL.labels(
                    method=method,
                    endpoint=self._normalize_path(path),
                    status_code="500",
                ).inc()
                API_ERRORS_TOTAL.labels(
                    endpoint=self._normalize_path(path),
                    error_type=type(e).__name__,
                ).inc()

            raise

        finally:
            # Always clear context
            clear_request_context()

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request, handling proxies."""
        # Check X-Forwarded-For header (from load balancer/proxy)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # Take the first IP in the chain (original client)
            return forwarded_for.split(",")[0].strip()

        # Check X-Real-IP (nginx proxy)
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip

        # Fall back to direct client
        if request.client:
            return request.client.host

        return "unknown"

    def _normalize_path(self, path: str) -> str:
        """
        Normalize path for metrics labels.
        Replaces IDs with placeholders to reduce cardinality.
        """
        parts = path.split("/")
        normalized = []

        for i, part in enumerate(parts):
            # Skip empty parts
            if not part:
                normalized.append(part)
                continue

            # Replace likely IDs with placeholder
            if self._looks_like_id(part):
                normalized.append("{id}")
            else:
                normalized.append(part)

        return "/".join(normalized)

    def _looks_like_id(self, part: str) -> bool:
        """Check if a path part looks like an ID."""
        # UUID pattern
        if len(part) == 36 and part.count("-") == 4:
            return True

        # Convex ID pattern (j5... or similar)
        if len(part) > 20 and part[0].isalpha():
            return True

        # Numeric ID
        if part.isdigit() and len(part) > 4:
            return True

        # Hex string (e.g., MongoDB ObjectId)
        if len(part) == 24:
            try:
                int(part, 16)
                return True
            except ValueError:
                pass

        return False


class HealthCheckMiddleware(BaseHTTPMiddleware):
    """
    Lightweight middleware for health check bypass.
    Optimizes health check response time by skipping
    other middleware processing.
    """

    HEALTH_PATHS = {"/health", "/healthz", "/ready", "/live"}

    async def dispatch(self, request: Request, call_next) -> Response:
        """Fast-path health checks."""
        if request.url.path in self.HEALTH_PATHS and request.method == "GET":
            # Return minimal health response
            # Note: Full health check still available at /health via route
            return Response(
                content='{"status":"ok"}',
                status_code=200,
                media_type="application/json",
            )

        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add security headers to all responses.
    Implements OWASP security recommendations.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        """Add security headers to response."""
        # Skip security headers for OPTIONS requests (CORS preflight)
        if request.method == "OPTIONS":
            return await call_next(request)

        response = await call_next(request)

        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"

        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"

        # Enable XSS filter
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Referrer policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Content Security Policy (basic, adjust as needed)
        # Note: This is a restrictive policy, relaxed for API connectivity
        if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; "
                "font-src 'self'; "
                "connect-src 'self' http://localhost:5173 http://127.0.0.1:5173 http://localhost:3000"
            )

        # HSTS (only in production with HTTPS)
        # response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        return response


class AuditLogMiddleware(BaseHTTPMiddleware):
    """
    Middleware for audit logging of sensitive operations.
    Records user actions for compliance and security auditing.
    """

    # Methods and paths that should be audit logged
    AUDIT_OPERATIONS = {
        ("POST", "/api/process"),
        ("DELETE", "/api/documents"),
        ("POST", "/query/ask"),
        ("POST", "/graph/build"),
        ("PUT", "/api/documents"),
    }

    # Paths that contain sensitive operations (partial match)
    SENSITIVE_PATH_PATTERNS = [
        "/api/documents",
        "/api/keys",
        "/settings",
        "/admin",
    ]

    async def dispatch(self, request: Request, call_next) -> Response:
        """Log audit events for sensitive operations."""
        method = request.method
        path = request.url.path

        # Check if this is an auditable operation
        should_audit = self._should_audit(method, path)

        if should_audit:
            # Get user context
            user_id = getattr(request.state, "user_id", None) or request.headers.get("X-User-ID")
            workspace_id = getattr(request.state, "workspace_id", None) or request.headers.get(
                "X-Workspace-ID"
            )
            request_id = getattr(request.state, "request_id", None)

            # Log before processing
            logger.info(
                f"Audit: {method} {path} initiated",
                extra={
                    "event": "audit_operation_started",
                    "audit": True,
                    "method": method,
                    "path": path,
                    "user_id": user_id,
                    "workspace_id": workspace_id,
                    "request_id": request_id,
                    "client_ip": self._get_client_ip(request),
                    "user_agent": request.headers.get("User-Agent"),
                },
            )

        response = await call_next(request)

        if should_audit:
            # Log after processing
            logger.info(
                f"Audit: {method} {path} completed with status {response.status_code}",
                extra={
                    "event": "audit_operation_completed",
                    "audit": True,
                    "method": method,
                    "path": path,
                    "status_code": response.status_code,
                    "user_id": user_id,
                    "workspace_id": workspace_id,
                    "request_id": request_id,
                },
            )

        return response

    def _should_audit(self, method: str, path: str) -> bool:
        """Determine if operation should be audit logged."""
        # Check exact matches
        if (method, path) in self.AUDIT_OPERATIONS:
            return True

        # Check pattern matches for write operations
        if method in ("POST", "PUT", "DELETE", "PATCH"):
            for pattern in self.SENSITIVE_PATH_PATTERNS:
                if pattern in path:
                    return True

        return False

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request."""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.client.host if request.client else "unknown"
