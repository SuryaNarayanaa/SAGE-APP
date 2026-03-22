"""
Authentication middleware for FastAPI.
Verifies API keys and attaches user context to requests.
"""

import logging
import hashlib
import hmac
from collections.abc import Awaitable, Callable
from typing import Optional

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from ..config.settings import settings
from ..auth.api_keys import extract_key_prefix
from ..auth.models import UserContext

# from ..services.convex_client import convex_client
from ..services.convex_client import ConvexClient

logger = logging.getLogger(__name__)

# HTTP Bearer token security
security = HTTPBearer(auto_error=False)
INTERNAL_USER_HEADER = "X-Sage-Internal-User"
INTERNAL_WORKSPACE_HEADER = "X-Sage-Internal-Workspace"
INTERNAL_SIGNATURE_HEADER = "X-Sage-Internal-Signature"


def _get_convex_client_dependency() -> ConvexClient:
    """Import Convex dependency lazily to avoid circular imports."""
    from ..api.dependencies import get_convex_client

    return get_convex_client()


def _is_public_path(path: str) -> bool:
    """Return True when the request path is public."""
    if path in settings.auth_public_endpoints:
        return True
    return path.startswith("/docs") or path.startswith("/redoc")


def _build_internal_signature(user_id: str, workspace_id: str | None) -> str:
    """Return HMAC signature for trusted internal service headers."""
    payload = f"{user_id}:{workspace_id or ''}"
    return hmac.new(
        settings.webhook_secret.encode(),
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()


def _get_internal_user_context(request: Request) -> Optional[UserContext]:
    """Build request user context from signed internal headers when present."""
    user_id = request.headers.get(INTERNAL_USER_HEADER)
    if not user_id:
        return None

    workspace_id = request.headers.get(INTERNAL_WORKSPACE_HEADER)
    signature = request.headers.get(INTERNAL_SIGNATURE_HEADER)
    if not signature:
        raise HTTPException(status_code=401, detail="Missing internal request signature")

    expected_signature = _build_internal_signature(user_id, workspace_id)
    if not hmac.compare_digest(signature, expected_signature):
        raise HTTPException(status_code=401, detail="Invalid internal request signature")

    return UserContext(
        user_id=user_id,
        workspace_id=workspace_id,
        scopes=["admin:*"],
        api_key_id="internal-service",
    )


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """Optionally enforce API-key auth at the middleware layer."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable],
    ):
        """Authenticate API requests when auth is enabled."""
        try:
            internal_user_context = _get_internal_user_context(request)
            if internal_user_context:
                request.state.user_context = internal_user_context
        except HTTPException as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
                headers=exc.headers or {},
            )

        if not settings.require_auth or _is_public_path(request.url.path):
            return await call_next(request)

        if getattr(request.state, "user_context", None):
            return await call_next(request)

        authorization = request.headers.get("Authorization", "")
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token:
            return JSONResponse(
                status_code=401,
                content={"detail": "Missing authorization header"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not token.startswith("sage_"):
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid API key format"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            key_prefix = extract_key_prefix(token)
            if not key_prefix:
                raise HTTPException(status_code=401, detail="Invalid API key format")

            from ..api.dependencies import get_convex_client

            convex_client = get_convex_client()
            key_data = await convex_client.verify_api_key(token, key_prefix)
            if not key_data:
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Invalid or expired API key"},
                    headers={"WWW-Authenticate": "Bearer"},
                )

            request.state.user_context = UserContext(
                user_id=key_data["user_id"],
                workspace_id=key_data.get("workspace_id"),
                scopes=key_data.get("scopes", []),
                api_key_id=key_data["key_id"],
            )
        except HTTPException as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
                headers=exc.headers or {},
            )
        except Exception as exc:
            logger.exception("API key middleware failed: %s", exc)
            return JSONResponse(
                status_code=500,
                content={"detail": "Authentication service temporarily unavailable"},
            )

        return await call_next(request)


def get_request_user_context(request: Request) -> Optional[UserContext]:
    """Return request-scoped user context when auth middleware set it."""
    return getattr(request.state, "user_context", None)


async def verify_api_key(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security),
    convex_client: ConvexClient = Depends(_get_convex_client_dependency),
) -> UserContext:
    """
    Verify API key and return user context.

    This is a FastAPI dependency that should be used on protected endpoints:

    ```python
    @router.get("/protected")
    async def protected_endpoint(user: UserContext = Depends(verify_api_key)):
        # user contains: user_id, workspace_id, scopes, api_key_id
        pass
    ```

    Args:
        credentials: Bearer token from Authorization header

    Returns:
        UserContext with user_id, workspace_id, scopes, api_key_id

    Raises:
        HTTPException: 401 if API key is invalid or expired
    """
    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Missing authorization header. Include: Authorization: Bearer YOUR_API_KEY",
            headers={"WWW-Authenticate": "Bearer"},
        )

    api_key = credentials.credentials

    # Validate key format
    if not api_key.startswith("sage_"):
        raise HTTPException(
            status_code=401,
            detail="Invalid API key format. Keys must start with 'sage_'",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        # Extract key prefix for lookup
        key_prefix = extract_key_prefix(api_key)
        if not key_prefix:
            raise HTTPException(
                status_code=401,
                detail="Invalid API key format",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Look up key in Convex by prefix
        key_data = await convex_client.verify_api_key(api_key, key_prefix)

        if not key_data:
            logger.warning(f"Invalid API key attempt: prefix={key_prefix}")
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired API key",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Return user context
        return UserContext(
            user_id=key_data["user_id"],
            workspace_id=key_data.get("workspace_id"),
            scopes=key_data.get("scopes", []),
            api_key_id=key_data["key_id"],
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"API key verification failed: {e}")
        raise HTTPException(
            status_code=500,
            detail="Authentication service temporarily unavailable",
        )


def require_scope(scope: str):
    """
    Dependency that requires a specific scope/permission.

    Usage:
    ```python
    @router.delete("/documents/{doc_id}")
    async def delete_document(
        doc_id: str,
        user: UserContext = Depends(verify_api_key),
        _: None = Depends(require_scope("delete:documents"))
    ):
        # Only executes if user has delete:documents scope
        pass
    ```

    Args:
        scope: Required scope (e.g., "write:documents")

    Returns:
        FastAPI dependency function

    Raises:
        HTTPException: 403 if user lacks the required scope
    """

    async def check_scope(user: UserContext = Depends(verify_api_key)) -> None:
        if not user.has_scope(scope):
            logger.warning(
                f"Forbidden: user {user.user_id} lacks scope '{scope}' (has: {user.scopes})"
            )
            raise HTTPException(
                status_code=403,
                detail=f"Insufficient permissions. Required: {scope}",
            )

    return check_scope


def require_any_scope(*scopes: str):
    """
    Dependency that requires at least one of the specified scopes.

    Usage:
    ```python
    @router.get("/documents")
    async def list_documents(
        user: UserContext = Depends(verify_api_key),
        _: None = Depends(require_any_scope("read:documents", "admin:*"))
    ):
        pass
    ```

    Args:
        scopes: Required scopes (needs at least one)

    Returns:
        FastAPI dependency function

    Raises:
        HTTPException: 403 if user lacks all specified scopes
    """

    async def check_any_scope(user: UserContext = Depends(verify_api_key)) -> None:
        if not any(user.has_scope(scope) for scope in scopes):
            logger.warning(
                f"Forbidden: user {user.user_id} lacks any of {scopes} (has: {user.scopes})"
            )
            raise HTTPException(
                status_code=403,
                detail=f"Insufficient permissions. Required one of: {', '.join(scopes)}",
            )

    return check_any_scope


# Optional authentication - doesn't fail if no key provided
async def optional_auth(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security),
    convex_client: ConvexClient = Depends(_get_convex_client_dependency),
) -> Optional[UserContext]:
    """
    Optional authentication dependency.

    Returns user context if valid API key is provided, None otherwise.
    Does not raise exception if no credentials provided.

    Usage:
    ```python
    @router.get("/public-or-private")
    async def mixed_endpoint(user: Optional[UserContext] = Depends(optional_auth)):
        if user:
            # Authenticated - show more data
            pass
        else:
            # Unauthenticated - show public data only
            pass
    ```

    Args:
        credentials: Optional bearer token

    Returns:
        UserContext if authenticated, None otherwise
    """
    if not credentials:
        return None

    try:
        return await verify_api_key(credentials, convex_client)
    except HTTPException:
        return None
