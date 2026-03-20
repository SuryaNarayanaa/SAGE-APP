"""
Quota enforcement middleware.

Provides dependencies to check usage quotas before processing requests.
"""

from typing import Annotated

from fastapi import Depends, HTTPException
from starlette.status import HTTP_402_PAYMENT_REQUIRED

from ..api.dependencies import get_convex_client
from ..auth.models import UserContext
from ..middleware.auth import verify_api_key
from ..services.convex_client import ConvexClient


class QuotaCheck:
    """
    Dependency for checking quotas.

    Usage:
        @router.post("/process")
        async def process(
            request: Request,
            quota: dict = Depends(QuotaCheck("documents"))
        ):
            ...
    """

    def __init__(self, resource_type: str, quantity: int = 1):
        self.resource_type = resource_type
        self.quantity = quantity

    async def __call__(
        self,
        user: Annotated[UserContext, Depends(verify_api_key)],
        convex: Annotated[ConvexClient, Depends(get_convex_client)],
    ) -> dict:
        """
        Check quota for the user's workspace.

        Args:
            user: User context from auth middleware
            convex: Convex client

        Returns:
            Quota check result

        Raises:
            HTTPException(402): If quota is exceeded
        """
        workspace_id = user.workspace_id
        if not workspace_id:
            # If no workspace (e.g. admin or system), skip quota check
            return {"allowed": True, "unlimited": True}

        result = await convex.check_quota(
            workspace_id=workspace_id,
            resource_type=self.resource_type,
            requested_quantity=self.quantity,
        )

        if not result["allowed"]:
            raise HTTPException(
                status_code=HTTP_402_PAYMENT_REQUIRED,
                detail={
                    "error": "Quota exceeded",
                    "message": f"You have exceeded your {self.resource_type} limit.",
                    "limit": result["limit"],
                    "used": result["used"],
                    "reason": result.get("reason"),
                },
            )

        return result
