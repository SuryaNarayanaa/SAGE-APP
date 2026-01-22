"""
Authentication data models.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class APIKeyScope(str, Enum):
    """Available API key scopes/permissions."""

    # Document permissions
    READ_DOCUMENTS = "read:documents"
    WRITE_DOCUMENTS = "write:documents"
    DELETE_DOCUMENTS = "delete:documents"

    # Query permissions
    READ_QUERIES = "read:queries"
    WRITE_QUERIES = "write:queries"

    # Analytics permissions
    READ_ANALYTICS = "read:analytics"

    # Admin permissions
    ADMIN_WORKSPACE = "admin:workspace"
    ADMIN_USERS = "admin:users"

    # Full access
    ADMIN_ALL = "admin:*"


class UserContext(BaseModel):
    """
    User context extracted from authenticated API key.
    Passed to all authenticated endpoints.
    """

    user_id: str = Field(..., description="User ID from Convex")
    workspace_id: Optional[str] = Field(None, description="Current workspace ID")
    scopes: list[str] = Field(default_factory=list, description="Granted permissions")
    api_key_id: str = Field(..., description="API key ID (for logging)")

    def has_scope(self, scope: str) -> bool:
        """
        Check if user has a specific scope.

        Args:
            scope: Scope to check (e.g., "read:documents")

        Returns:
            True if user has the scope
        """
        # Admin wildcard grants all permissions
        if "admin:*" in self.scopes:
            return True

        return scope in self.scopes

    def require_scope(self, scope: str) -> None:
        """
        Require a specific scope or raise exception.

        Args:
            scope: Required scope

        Raises:
            PermissionError: If scope not granted
        """
        if not self.has_scope(scope):
            raise PermissionError(f"Missing required permission: {scope}")


class APIKeyCreate(BaseModel):
    """Request to create a new API key."""

    name: str = Field(..., description="Human-readable name for the key")
    scopes: list[APIKeyScope] = Field(..., description="Permissions to grant")
    expires_at: Optional[int] = Field(None, description="Expiration timestamp (ms)")


class APIKeyResponse(BaseModel):
    """Response when creating an API key."""

    api_key: str = Field(..., description="The actual key (show only once!)")
    key_id: str = Field(..., description="Key ID for reference")
    name: str
    scopes: list[str]
    created_at: int
    expires_at: Optional[int] = None
