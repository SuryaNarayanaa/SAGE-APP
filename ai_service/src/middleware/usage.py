"""
Usage tracking utilities.

Helpers for tracking resource usage in background tasks.
"""

import logging
from typing import Any, Optional

from ..api.dependencies import get_convex_client

logger = logging.getLogger(__name__)


async def track_usage(
    user_id: str,
    workspace_id: str,
    resource_type: str,
    action: str,
    quantity: int,
    metadata: Optional[dict[str, Any]] = None,
) -> None:
    """
    Track usage event (can be used as a background task).

    Args:
        user_id: User ID
        workspace_id: Workspace ID
        resource_type: Resource type
        action: Action name
        quantity: Amount used
        metadata: Optional metadata
    """
    try:
        client = get_convex_client()
        await client.track_usage(
            user_id=user_id,
            workspace_id=workspace_id,
            resource_type=resource_type,
            action=action,
            quantity=quantity,
            metadata=metadata,
        )
    except Exception as e:
        logger.warning(
            f"Usage tracking failed for {resource_type}/{action}: {e}",
            extra={
                "user_id": user_id,
                "workspace_id": workspace_id,
                "resource_type": resource_type,
                "action": action,
            },
        )
