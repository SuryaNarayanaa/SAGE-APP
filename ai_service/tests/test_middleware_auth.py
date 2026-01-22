"""
Tests for authentication middleware.
Tests API key verification and scope checking dependencies.
"""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from src.auth.models import UserContext
from src.middleware.auth import (
    optional_auth,
    require_any_scope,
    require_scope,
    verify_api_key,
)


class TestVerifyApiKey:
    """Tests for verify_api_key dependency."""

    @pytest.mark.asyncio
    async def test_missing_credentials_raises_401(self):
        """Test that missing credentials raise 401."""
        mock_convex = AsyncMock()

        with pytest.raises(HTTPException) as exc_info:
            await verify_api_key(credentials=None, convex_client=mock_convex)

        assert exc_info.value.status_code == 401
        assert "Missing authorization header" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_invalid_prefix_raises_401(self):
        """Test that keys not starting with 'sage_' raise 401."""
        mock_convex = AsyncMock()
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials="invalid_key_format"
        )

        with pytest.raises(HTTPException) as exc_info:
            await verify_api_key(credentials=credentials, convex_client=mock_convex)

        assert exc_info.value.status_code == 401
        assert "must start with 'sage_'" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_short_key_raises_401(self):
        """Test that keys too short for prefix extraction raise 401."""
        mock_convex = AsyncMock()
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials="sage_abc",  # Too short
        )

        with pytest.raises(HTTPException) as exc_info:
            await verify_api_key(credentials=credentials, convex_client=mock_convex)

        assert exc_info.value.status_code == 401
        assert "Invalid API key format" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_invalid_key_from_convex_raises_401(self):
        """Test that keys not found in Convex raise 401."""
        mock_convex = AsyncMock()
        mock_convex.verify_api_key = AsyncMock(return_value=None)

        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials="sage_abcdefghijklmnopqrstuvwxyz"
        )

        with pytest.raises(HTTPException) as exc_info:
            await verify_api_key(credentials=credentials, convex_client=mock_convex)

        assert exc_info.value.status_code == 401
        assert "Invalid or expired API key" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_valid_key_returns_user_context(self):
        """Test that valid keys return UserContext."""
        mock_convex = AsyncMock()
        mock_convex.verify_api_key = AsyncMock(
            return_value={
                "user_id": "user_123",
                "workspace_id": "ws_456",
                "scopes": ["read:documents", "write:documents"],
                "key_id": "key_789",
            }
        )

        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials="sage_abcdefghijklmnopqrstuvwxyz"
        )

        result = await verify_api_key(credentials=credentials, convex_client=mock_convex)

        assert isinstance(result, UserContext)
        assert result.user_id == "user_123"
        assert result.workspace_id == "ws_456"
        assert "read:documents" in result.scopes
        assert result.api_key_id == "key_789"

    @pytest.mark.asyncio
    async def test_convex_error_raises_500(self):
        """Test that Convex errors raise 500."""
        mock_convex = AsyncMock()
        mock_convex.verify_api_key = AsyncMock(side_effect=Exception("Connection error"))

        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials="sage_abcdefghijklmnopqrstuvwxyz"
        )

        with pytest.raises(HTTPException) as exc_info:
            await verify_api_key(credentials=credentials, convex_client=mock_convex)

        assert exc_info.value.status_code == 500
        assert "temporarily unavailable" in exc_info.value.detail


class TestRequireScope:
    """Tests for require_scope dependency factory."""

    @pytest.mark.asyncio
    async def test_user_with_scope_passes(self):
        """Test that users with required scope pass."""
        user = UserContext(
            user_id="user_123",
            workspace_id="ws_456",
            scopes=["read:documents", "write:documents"],
            api_key_id="key_789",
        )

        # Create the dependency
        check_scope = require_scope("read:documents")

        # Mock verify_api_key to return our user
        with patch(
            "src.middleware.auth.verify_api_key",
            new_callable=AsyncMock,
            return_value=user,
        ):
            # This should not raise
            result = await check_scope(user=user)
            assert result is None

    @pytest.mark.asyncio
    async def test_user_without_scope_raises_403(self):
        """Test that users without required scope get 403."""
        user = UserContext(
            user_id="user_123",
            workspace_id="ws_456",
            scopes=["read:documents"],  # Missing write scope
            api_key_id="key_789",
        )

        check_scope = require_scope("write:documents")

        with pytest.raises(HTTPException) as exc_info:
            await check_scope(user=user)

        assert exc_info.value.status_code == 403
        assert "Insufficient permissions" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_admin_wildcard_scope_passes(self):
        """Test that admin:* scope passes all checks."""
        user = UserContext(
            user_id="admin_123",
            workspace_id="ws_456",
            scopes=["admin:*"],
            api_key_id="key_789",
        )

        check_scope = require_scope("delete:documents")

        # Admin should pass any scope check
        result = await check_scope(user=user)
        assert result is None


class TestRequireAnyScope:
    """Tests for require_any_scope dependency factory."""

    @pytest.mark.asyncio
    async def test_user_with_one_scope_passes(self):
        """Test that users with at least one scope pass."""
        user = UserContext(
            user_id="user_123",
            workspace_id="ws_456",
            scopes=["read:documents"],
            api_key_id="key_789",
        )

        check_scope = require_any_scope("read:documents", "admin:*")

        result = await check_scope(user=user)
        assert result is None

    @pytest.mark.asyncio
    async def test_user_without_any_scope_raises_403(self):
        """Test that users without any required scope get 403."""
        user = UserContext(
            user_id="user_123",
            workspace_id="ws_456",
            scopes=["read:queries"],  # Wrong scope
            api_key_id="key_789",
        )

        check_scope = require_any_scope("read:documents", "write:documents")

        with pytest.raises(HTTPException) as exc_info:
            await check_scope(user=user)

        assert exc_info.value.status_code == 403
        assert "Required one of" in exc_info.value.detail


class TestOptionalAuth:
    """Tests for optional_auth dependency."""

    @pytest.mark.asyncio
    async def test_no_credentials_returns_none(self):
        """Test that missing credentials return None without error."""
        mock_convex = AsyncMock()

        result = await optional_auth(credentials=None, convex_client=mock_convex)

        assert result is None

    @pytest.mark.asyncio
    async def test_valid_credentials_returns_user(self):
        """Test that valid credentials return UserContext."""
        mock_convex = AsyncMock()
        mock_convex.verify_api_key = AsyncMock(
            return_value={
                "user_id": "user_123",
                "workspace_id": "ws_456",
                "scopes": ["read:documents"],
                "key_id": "key_789",
            }
        )

        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials="sage_abcdefghijklmnopqrstuvwxyz"
        )

        result = await optional_auth(credentials=credentials, convex_client=mock_convex)

        assert isinstance(result, UserContext)
        assert result.user_id == "user_123"

    @pytest.mark.asyncio
    async def test_invalid_credentials_returns_none(self):
        """Test that invalid credentials return None without error."""
        mock_convex = AsyncMock()
        mock_convex.verify_api_key = AsyncMock(return_value=None)

        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials="sage_abcdefghijklmnopqrstuvwxyz"
        )

        result = await optional_auth(credentials=credentials, convex_client=mock_convex)

        assert result is None
