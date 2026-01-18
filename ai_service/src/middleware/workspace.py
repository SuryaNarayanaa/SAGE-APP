"""
Workspace access control middleware.
Ensures users can only access resources in their permitted workspaces.
"""

import logging

from fastapi import Depends, HTTPException

from ..api.dependencies import get_convex_client
from ..auth.models import UserContext
from ..middleware.auth import verify_api_key

# from ..services.convex_client import convex_client
from ..services.convex_client import ConvexClient

logger = logging.getLogger(__name__)


async def verify_workspace_access(
    workspace_id: str,
    user: UserContext = Depends(verify_api_key),
    required_permission: str = "read",
    convex_client: ConvexClient = Depends(get_convex_client),
) -> UserContext:
    """
    Verify user has access to a specific workspace.

    This is a FastAPI dependency for workspace-scoped endpoints:

    ```python
    @router.get("/workspaces/{workspace_id}/documents")
    async def list_documents(
        workspace_id: str,
        user: UserContext = Depends(verify_workspace_access)
    ):
        # User has been verified to have access to workspace_id
        pass
    ```

    Args:
        workspace_id: Workspace ID to check access for
        user: Authenticated user context
        required_permission: Required permission level ("read", "write", "admin")

    Returns:
        UserContext (same as input, for convenience)

    Raises:
        HTTPException: 403 if user doesn't have access or 404 if workspace doesn't exist
    """
    try:
        # Get user's role in the workspace
        user_role = await convex_client.get_user_workspace_role(
            user_id=user.user_id, workspace_id=workspace_id
        )

        if not user_role:
            # User is not a member of this workspace
            logger.warning(f"Access denied: user {user.user_id} not in workspace {workspace_id}")
            raise HTTPException(
                status_code=404,
                detail="Workspace not found",  # Don't reveal existence
            )

        # Check if user's role has the required permission
        if not _has_workspace_permission(user_role, required_permission):
            logger.warning(
                f"Forbidden: user {user.user_id} role '{user_role}' "
                f"lacks '{required_permission}' in workspace {workspace_id}"
            )
            raise HTTPException(
                status_code=403,
                detail=f"Insufficient permissions. Your role '{user_role}' "
                f"cannot perform this action.",
            )

        # Access granted
        return user

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Workspace access verification failed: {e}")
        raise HTTPException(status_code=500, detail="Access verification temporarily unavailable")


async def verify_document_access(
    document_id: str,
    user: UserContext = Depends(verify_api_key),
    required_permission: str = "read",
    convex_client: ConvexClient = Depends(get_convex_client),
) -> tuple[UserContext, str]:
    """
    Verify user has access to a specific document.

    Gets the document's workspace and verifies access.

    Args:
        document_id: Document ID to check access for
        user: Authenticated user context
        required_permission: Required permission level

    Returns:
        Tuple of (user_context, workspace_id)

    Raises:
        HTTPException: 403 if access denied, 404 if document not found
    """
    try:
        # Get document's workspace
        document = await convex_client.get_document(document_id)

        if not document:
            raise HTTPException(status_code=404, detail="Document not found")

        workspace_id = document.get("workspace_id")
        if not workspace_id:
            logger.error(f"Document {document_id} has no workspace_id")
            raise HTTPException(status_code=500, detail="Invalid document data")

        # Verify workspace access
        await verify_workspace_access(workspace_id, user, required_permission)

        return user, workspace_id

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Document access verification failed: {e}")
        raise HTTPException(status_code=500, detail="Access verification temporarily unavailable")


def _has_workspace_permission(role: str, required_permission: str) -> bool:
    """
    Check if a workspace role has a specific permission.

    Permission hierarchy:
    - viewer: read only
    - member: read + write
    - admin: read + write + admin
    - owner: read + write + admin + delete

    Args:
        role: User's role in the workspace
        required_permission: Required permission level

    Returns:
        True if role has the permission
    """
    # Define permission hierarchy
    ROLE_PERMISSIONS = {
        "viewer": ["read"],
        "member": ["read", "write"],
        "admin": ["read", "write", "admin"],
        "owner": ["read", "write", "admin", "delete", "transfer"],
    }

    permissions = ROLE_PERMISSIONS.get(role, [])
    return required_permission in permissions


def require_workspace_permission(permission: str):
    """
    Dependency factory for workspace permission checking.

    Usage:
    ```python
    @router.delete("/workspaces/{workspace_id}/documents/{doc_id}")
    async def delete_document(
        workspace_id: str,
        doc_id: str,
        user: UserContext = Depends(require_workspace_permission("delete"))
    ):
        # User has delete permission in workspace
        pass
    ```

    Args:
        permission: Required permission ("read", "write", "admin", "delete")

    Returns:
        FastAPI dependency function
    """

    async def check_permission(
        workspace_id: str,
        user: UserContext = Depends(verify_api_key),
        convex_client: ConvexClient = Depends(get_convex_client),
    ) -> UserContext:
        return await verify_workspace_access(workspace_id, user, permission, convex_client)

    return check_permission
