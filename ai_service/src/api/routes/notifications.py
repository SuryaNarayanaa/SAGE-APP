"""
WebSocket routes for real-time notifications and job progress.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Optional
import logging
import asyncio
import json

from src.services.job_manager import job_manager, Job

logger = logging.getLogger(__name__)

router = APIRouter(tags=["notifications"])


class ConnectionManager:
    """Manages WebSocket connections."""

    def __init__(self):
        self.active_connections: list[WebSocket] = []
        self.job_subscriptions: dict[str, list[WebSocket]] = {}  # job_id -> [websockets]

    async def connect(self, websocket: WebSocket):
        """Accept new connection."""
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        """Handle disconnection."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

        # Remove from subscriptions
        for job_id in list(self.job_subscriptions.keys()):
            if websocket in self.job_subscriptions[job_id]:
                self.job_subscriptions[job_id].remove(websocket)
                if not self.job_subscriptions[job_id]:
                    del self.job_subscriptions[job_id]

    async def subscribe(self, websocket: WebSocket, job_id: str):
        """Subscribe connection to specific job updates."""
        if job_id not in self.job_subscriptions:
            self.job_subscriptions[job_id] = []

            # Register listener with job manager if first subscriber
            job_manager.add_listener(job_id, self._create_job_listener(job_id))

        if websocket not in self.job_subscriptions[job_id]:
            self.job_subscriptions[job_id].append(websocket)
            logger.info(f"Subscribed websocket to job {job_id}")

    def _create_job_listener(self, job_id: str):
        """Create a callback for job manager updates."""

        async def listener(event: str, job: Job):
            if job_id in self.job_subscriptions:
                # Use camelCase for frontend compatibility
                message = {
                    "type": "job_update",
                    "event": event,
                    "jobId": job.id,
                    "job_id": job.id,  # Keep snake_case for backward compatibility
                    "status": job.status.value,
                    "progress": job.progress,
                    "message": job.message,
                    "currentStep": job.current_step.value if job.current_step else None,
                    "current_step": job.current_step.value if job.current_step else None,
                    "updatedAt": job.completed_at.isoformat()
                    if job.completed_at
                    else job.started_at.isoformat()
                    if job.started_at
                    else None,
                }
                await self.broadcast_to_job(job_id, message)

                # Cleanup listener if job finished
                if event in ["completed", "failed", "cancelled"]:
                    # We keep the subscription open for a bit so client gets the final message
                    # But ideally we should remove the listener from job manager eventually
                    pass

        return listener

    async def broadcast_to_job(self, job_id: str, message: dict):
        """Send message to all subscribers of a job."""
        if job_id in self.job_subscriptions:
            # Copy list to avoid modification during iteration
            connections = list(self.job_subscriptions[job_id])
            for connection in connections:
                try:
                    await connection.send_json(message)
                except Exception as e:
                    logger.error(f"Error broadcasting to websocket: {e}")
                    self.disconnect(connection)

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """Send message to specific connection."""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")
            self.disconnect(websocket)


manager = ConnectionManager()


@router.websocket("/ws/notifications")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time notifications.
    Clients can subscribe to job updates by sending {"action": "subscribe", "jobId": "..."}
    """
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()

            action = data.get("action")

            if action == "subscribe":
                # Support both camelCase and snake_case
                job_id = data.get("jobId") or data.get("job_id")
                if job_id:
                    await manager.subscribe(websocket, job_id)
                    # Send current state immediately
                    job = await job_manager.get_job(job_id)
                    if job:
                        await manager.send_personal_message(
                            {
                                "type": "job_state",
                                "jobId": job.id,
                                "job_id": job.id,
                                "status": job.status.value,
                                "progress": job.progress,
                                "message": job.message,
                                "currentStep": job.current_step.value if job.current_step else None,
                                "current_step": job.current_step.value
                                if job.current_step
                                else None,
                            },
                            websocket,
                        )
                    else:
                        await manager.send_personal_message(
                            {"type": "error", "message": f"Job {job_id} not found"}, websocket
                        )
                else:
                    await manager.send_personal_message(
                        {"type": "error", "message": "Missing job_id or jobId"}, websocket
                    )

            elif action == "ping":
                await manager.send_personal_message({"type": "pong"}, websocket)

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)
