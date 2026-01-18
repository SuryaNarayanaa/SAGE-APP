"""
Authentication middleware for FastAPI.
Verifies API keys and attaches user context to requests.
"""

import logging
from typing import Optional

from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..api.dependencies import get_convex_client
from ..auth.api_keys import extract_key_prefix
from ..auth.models import UserContext

# from ..services.convex_client import convex_client
from ..services.convex_client import ConvexClient

logger = logging.getLogger(__name__)

# HTTP Bearer token security
security = HTTPBearer(auto_error=False)


async def verify_api_key(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security),
    convex_client: ConvexClient = Depends(get_convex_client),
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
    convex_client: ConvexClient = Depends(get_convex_client),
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
