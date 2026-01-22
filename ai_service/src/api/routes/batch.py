"""
Batch processing and chat API routes.
Handles bulk operations and conversation management.
"""

import json
import logging
from typing import Any, List, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from ...generation.conversation import conversation_manager
from ...services.job_manager import job_manager
from ...services.pipeline import pipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/batch", tags=["batch"])


# ==================== Batch Processing ====================


class BatchItem(BaseModel):
    """Single item in a batch request."""

    model_config = ConfigDict(populate_by_name=True)

    type: str = Field(..., description="Item type: 'convex' or 'url'")

    # For Convex items
    document_id: Optional[str] = Field(None, alias="documentId")
    storage_id: Optional[str] = Field(None, alias="storageId")
    filename: Optional[str] = None
    file_type: Optional[str] = Field(None, alias="fileType")

    # For URL items
    url: Optional[str] = None


class BatchRequest(BaseModel):
    """Batch processing request."""

    model_config = ConfigDict(populate_by_name=True)

    items: List[BatchItem]
    max_concurrent: int = Field(3, ge=1, le=10, alias="maxConcurrent")


class BatchResponse(BaseModel):
    """Batch processing response."""

    model_config = ConfigDict(populate_by_name=True)

    job_ids: List[str] = Field(..., alias="jobIds")
    message: str


@router.post("/process", response_model=BatchResponse)
async def batch_process(request: BatchRequest, background_tasks: BackgroundTasks) -> BatchResponse:
    """
    Process multiple documents in batch.

    Accepts a mix of Convex storage items and URLs.
    Returns job IDs for tracking.
    """
    # Validate items
    for item in request.items:
        if item.type == "convex":
            if not all([item.document_id, item.storage_id, item.filename]):
                raise HTTPException(
                    status_code=400,
                    detail="Convex items require document_id, storage_id, and filename",
                )
        elif item.type == "url":
            if not item.url:
                raise HTTPException(status_code=400, detail="URL items require url field")
        else:
            raise HTTPException(status_code=400, detail=f"Unknown item type: {item.type}")

    # Create jobs for each item
    job_ids = []
    for item in request.items:
        if item.type == "convex":
            # We know document_id is present due to validation above, but mypy might not
            if item.document_id:
                job = await job_manager.create_job(item.document_id)
            else:
                continue  # Should not happen
        else:
            if item.url:
                job = await job_manager.create_job(item.url[:50])
            else:
                continue
        job_ids.append(job.id)

    # Process in background
    async def process_batch():
        items = [item.model_dump() for item in request.items]
        await pipeline.process_batch(items, request.max_concurrent)

    background_tasks.add_task(process_batch)

    return BatchResponse(
        job_ids=job_ids, message=f"Processing {len(request.items)} items in background"
    )


@router.get("/status")
async def get_batch_status(job_ids: str) -> dict[str, Any]:
    """
    Get status for multiple jobs.

    Args:
        job_ids: Comma-separated job IDs
    """
    ids = [jid.strip() for jid in job_ids.split(",")]

    statuses = []
    for job_id in ids:
        job = await job_manager.get_job(job_id)
        if job:
            statuses.append(job.to_dict())
        else:
            statuses.append({"id": job_id, "status": "not_found"})

    return {"jobs": statuses}


# ==================== Conversation/Chat ====================

chat_router = APIRouter(prefix="/chat", tags=["chat"])


class CreateConversationRequest(BaseModel):
    """Request to create a new conversation."""

    model_config = ConfigDict(populate_by_name=True)

    user_id: Optional[str] = Field(None, alias="userId")
    document_ids: Optional[List[str]] = Field(None, alias="documentIds")
    title: Optional[str] = None


class ChatMessage(BaseModel):
    """Chat message request."""

    model_config = ConfigDict(populate_by_name=True)

    message: str
    use_web_search: bool = Field(True, alias="useWebSearch")
    max_contexts: int = Field(10, alias="maxContexts")


class ConversationResponse(BaseModel):
    """Conversation data response."""

    model_config = ConfigDict(populate_by_name=True)

    id: str
    title: Optional[str]
    message_count: int = Field(..., alias="messageCount")
    created_at: str = Field(..., alias="createdAt")


@chat_router.post("/conversations", response_model=ConversationResponse)
async def create_conversation(request: CreateConversationRequest) -> ConversationResponse:
    """Create a new conversation session."""
    conversation = await conversation_manager.create_conversation(
        user_id=request.user_id, document_ids=request.document_ids, title=request.title
    )

    return ConversationResponse(
        id=conversation.id,
        title=conversation.title,
        message_count=len(conversation.messages),
        created_at=conversation.created_at.isoformat(),
    )


@chat_router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str) -> dict[str, Any]:
    """Get a conversation by ID."""
    conversation = await conversation_manager.get_conversation(conversation_id)

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return conversation.to_dict()


@chat_router.post("/conversations/{conversation_id}/messages")
async def send_message(conversation_id: str, request: ChatMessage) -> dict[str, Any]:
    """
    Send a message and get a response.

    Maintains conversation history for context.
    """
    try:
        message = await conversation_manager.chat(
            conversation_id=conversation_id,
            message=request.message,
            use_web_search=request.use_web_search,
            max_contexts=request.max_contexts,
        )

        return message.to_dict()

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception(f"Chat failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@chat_router.post("/conversations/{conversation_id}/messages/stream")
async def send_message_stream(conversation_id: str, request: ChatMessage) -> StreamingResponse:
    """
    Send a message with streaming response.

    Returns Server-Sent Events with response chunks.
    """

    async def generate():
        try:
            async for chunk in conversation_manager.chat_stream(
                conversation_id=conversation_id,
                message=request.message,
                use_web_search=request.use_web_search,
                max_contexts=request.max_contexts,
            ):
                yield f"data: {json.dumps({'text': chunk})}\n\n"

            yield "data: [DONE]\n\n"

        except ValueError as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
        except Exception as e:
            logger.exception(f"Stream chat failed: {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@chat_router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str) -> dict[str, str]:
    """Delete a conversation."""
    success = await conversation_manager.delete_conversation(conversation_id)

    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return {"message": "Conversation deleted"}


@chat_router.get("/conversations/user/{user_id}")
async def get_user_conversations(user_id: str) -> dict[str, Any]:
    """Get all conversations for a user."""
    conversations = await conversation_manager.get_user_conversations(user_id)

    return {
        "user_id": user_id,
        "conversations": [
            {
                "id": c.id,
                "title": c.title,
                "message_count": len(c.messages),
                "updated_at": c.updated_at.isoformat(),
            }
            for c in conversations
        ],
    }


# Combine routers
router.include_router(chat_router)
