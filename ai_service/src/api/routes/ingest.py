"""
Ingestion API routes for document processing.
Handles file upload, processing triggers, and status queries.
"""

import logging
import os
import tempfile
import uuid
import hashlib
import hmac
from urllib.parse import urlparse
from typing import Any, Optional

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from ...config.settings import settings
from ...middleware.auth import get_request_user_context

# from ...ingestion.orchestrator import orchestrator  # Removed
from ...ingestion.orchestrator import IngestionOrchestrator
from ...knowledge_graph.graph_builder import GraphBuilder
from ...knowledge_graph.neo4j_client import Neo4jClient

# from ...services.convex_client import convex_client # Removed
from ...services.convex_client import ConvexClient
from ..dependencies import get_convex_client, get_graph_builder, get_neo4j_client, get_orchestrator

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["ingestion"])


def _resolve_effective_user_id(request: Request, user_id: str | None = None) -> str | None:
    """Resolve user ID from auth context when available."""
    user_context = get_request_user_context(request)
    if user_context:
        return user_context.user_id
    return user_id


def _resolve_effective_workspace_id(
    request: Request, workspace_id: str | None = None
) -> str | None:
    """Resolve workspace ID from auth context when available."""
    user_context = get_request_user_context(request)
    if user_context:
        return user_context.workspace_id
    return workspace_id


def _ensure_document_access(document_user_id: str | None, user_id: str | None) -> None:
    """Reject access when a scoped document belongs to another user."""
    if user_id and document_user_id and document_user_id != user_id:
        raise HTTPException(status_code=404, detail="Document not found")


def _verify_webhook_signature(payload: str, signature: str | None) -> bool:
    """Verify HMAC-SHA256 signature for internal webhooks."""
    if not signature:
        return False

    expected_signature = hmac.new(
        settings.webhook_secret.encode(),
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(signature, expected_signature)


def _is_allowed_download_url(file_url: str) -> bool:
    """Restrict server-side downloads to trusted hosts."""
    parsed = urlparse(file_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False

    allowed_hosts = {urlparse(settings.convex_url).hostname, "localhost", "127.0.0.1"}
    return parsed.hostname in {host for host in allowed_hosts if host}


class ProcessRequest(BaseModel):
    """Request to process a file from Convex storage."""

    storage_id: str = Field(..., description="Convex file storage ID", alias="storageId")
    document_id: str = Field(..., description="Convex document ID", alias="documentId")
    filename: str = Field(..., description="Original filename")
    file_type: str = Field(..., description="File type", alias="fileType")
    file_url: Optional[str] = Field(
        None, description="Direct URL to download the file", alias="fileUrl"
    )
    callback_url: Optional[str] = Field(
        None, description="Webhook URL for completion callback", alias="callbackUrl"
    )
    user_id: Optional[str] = Field(None, description="User ID", alias="userId")
    workspace_id: Optional[str] = Field(None, description="Workspace ID", alias="workspaceId")

    model_config = ConfigDict(populate_by_name=True)


class ProcessURLRequest(BaseModel):
    """Request to process a URL."""

    url: str = Field(..., description="URL to process (web page or YouTube)")
    document_id: Optional[str] = Field(
        None, description="Document ID (generated if not provided)", alias="documentId"
    )
    user_id: Optional[str] = Field(None, description="User who owns the document", alias="userId")
    workspace_id: Optional[str] = Field(None, description="Workspace ID", alias="workspaceId")

    model_config = ConfigDict(populate_by_name=True)


class ProcessResponse(BaseModel):
    """Response from processing request."""

    model_config = ConfigDict(populate_by_name=True)

    success: bool
    document_id: str = Field(..., alias="documentId")
    message: str
    chunk_count: int = Field(0, alias="chunkCount")
    entity_count: int = Field(0, alias="entityCount")


class SupportedTypesResponse(BaseModel):
    """Response with supported file types."""

    types: dict


class BatchDeleteRequest(BaseModel):
    """Request to delete multiple documents."""

    document_ids: list[str] = Field(
        ..., description="List of document IDs to delete", alias="documentIds"
    )

    model_config = ConfigDict(populate_by_name=True)


@router.post("/process", response_model=ProcessResponse)
async def process_document(
    http_request: Request,
    request: ProcessRequest,
    background_tasks: BackgroundTasks,
    convex_client: ConvexClient = Depends(get_convex_client),
    orchestrator: IngestionOrchestrator = Depends(get_orchestrator),
    graph_builder: GraphBuilder = Depends(get_graph_builder),
) -> ProcessResponse:
    """
    Process a document from Convex storage.

    This endpoint is called by Convex HTTP actions to trigger
    AI processing of uploaded documents.

    Sends real-time progress updates to Convex during processing.
    """
    logger.info(f"Processing document: {request.filename}")
    effective_user_id = _resolve_effective_user_id(http_request, request.user_id)
    effective_workspace_id = _resolve_effective_workspace_id(http_request, request.workspace_id)

    # Check quotas if workspace_id is provided
    if effective_workspace_id:
        quota = await convex_client.check_quota(
            workspace_id=effective_workspace_id, resource_type="documents", requested_quantity=1
        )
        if not quota.get("allowed", True):
            await convex_client.update_document_status(
                request.document_id,
                "failed",
                f"Quota exceeded: {quota.get('reason', 'Document limit reached')}",
            )
            raise HTTPException(status_code=402, detail=f"Quota exceeded: {quota.get('reason')}")

    # Helper to send progress updates
    async def update_progress(step: str, progress: int, message: str = "") -> None:
        """Send progress update to Convex (non-blocking)."""
        try:
            await convex_client.update_job_progress(
                document_id=request.document_id,
                step=step,
                progress=progress,
                message=message,
            )
        except Exception as e:
            logger.debug(f"Progress update failed (non-critical): {e}")

    try:
        temp_path = None

        # Step 1: Download file (0-15%)
        await update_progress("processing", 5, "Downloading file...")

        # Download file from URL if provided
        if request.file_url:
            if not _is_allowed_download_url(request.file_url):
                raise HTTPException(status_code=400, detail="Untrusted file URL")
            async with httpx.AsyncClient() as client:
                max_size = settings.max_file_size_mb * 1024 * 1024  # Convert MB to bytes
                ext = os.path.splitext(request.filename)[1] or f".{request.file_type}"

                file_size = 0
                async with client.stream("GET", request.file_url) as response:
                    response.raise_for_status()

                    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as temp_file:
                        async for chunk in response.aiter_bytes():
                            file_size += len(chunk)
                            if file_size > max_size:
                                await update_progress("processing", 0, "File too large")
                                raise HTTPException(
                                    status_code=413,
                                    detail=(
                                        f"File too large. Maximum size: {settings.max_file_size_mb}MB, "
                                        f"got: {file_size / (1024 * 1024):.2f}MB"
                                    ),
                                )
                            temp_file.write(chunk)
                        temp_path = temp_file.name

                # Check storage quota if workspace_id provided
                if effective_workspace_id:
                    storage_quota = await convex_client.check_quota(
                        workspace_id=effective_workspace_id,
                        resource_type="storage",
                        requested_quantity=file_size,
                    )
                    if not storage_quota.get("allowed", True):
                        await update_progress("processing", 0, "Storage quota exceeded")
                        raise HTTPException(
                            status_code=402,
                            detail=f"Storage quota exceeded: {storage_quota.get('reason')}",
                        )
        else:
            # Try to download from Convex storage using storage_id
            temp_path_result = await convex_client.download_file(request.storage_id)
            if temp_path_result:
                temp_path = str(temp_path_result)

        await update_progress("processing", 15, "File downloaded")

        if not temp_path:
            return ProcessResponse(
                success=True,
                document_id=request.document_id,
                message=f"Document {request.filename} queued for processing (no file URL provided)",
                chunk_count=0,
                entity_count=0,
            )

        try:
            # Step 2: Parse the file (15-40%)
            await update_progress("processing", 20, "Parsing document...")
            result = await orchestrator.process(temp_path)
            await update_progress("processing", 40, "Document parsed")

            if not result.success:
                await update_progress("processing", 0, f"Parsing failed: {result.error}")
                # Update Convex with failure
                await convex_client.update_document_status(
                    request.document_id, "failed", result.error
                )
                raise HTTPException(status_code=400, detail=result.error)

            # Step 3: Build knowledge graph (40-90%)
            await update_progress("processing", 45, "Chunking text...")
            await update_progress("processing", 55, "Generating embeddings...")
            await update_progress("processing", 70, "Extracting entities...")

            document = await graph_builder.build_from_parser_result(
                result=result,
                document_id=request.document_id,
                filename=request.filename,
                file_type=request.file_type,
                user_id=effective_user_id,
            )

            await update_progress("processing", 90, "Building knowledge graph...")

            # Step 4: Finalize (90-100%)
            await update_progress("processing", 95, "Finalizing...")

            # Update Convex with success
            await convex_client.update_document_status(
                request.document_id,
                "completed",
                metadata={
                    "chunk_count": document.chunk_count,
                    "entity_count": document.entity_count,
                },
            )

            await update_progress("processing", 100, "Complete")

            return ProcessResponse(
                success=True,
                document_id=request.document_id,
                message=f"Document {request.filename} processed successfully",
                chunk_count=document.chunk_count,
                entity_count=document.entity_count,
            )

        finally:
            # Track usage
            if effective_workspace_id and effective_user_id:
                # Track document processing
                file_size = (
                    os.path.getsize(temp_path) if temp_path and os.path.exists(temp_path) else 0
                )
                background_tasks.add_task(
                    convex_client.track_usage,
                    user_id=effective_user_id,
                    workspace_id=effective_workspace_id,
                    resource_type="documents",
                    action="process",
                    quantity=1,
                    metadata={"documentId": request.document_id, "fileSize": file_size},
                )

                # Track storage usage
                if file_size > 0:
                    background_tasks.add_task(
                        convex_client.track_usage,
                        user_id=effective_user_id,
                        workspace_id=effective_workspace_id,
                        resource_type="storage",
                        action="store",
                        quantity=file_size,
                        metadata={"documentId": request.document_id},
                    )

                # Track API call
                background_tasks.add_task(
                    convex_client.track_usage,
                    user_id=effective_user_id,
                    workspace_id=effective_workspace_id,
                    resource_type="api_calls",
                    action="process_document",
                    quantity=1,
                )

            # Clean up temp file
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Processing failed: {e}")
        await update_progress("processing", 0, f"Error: {str(e)[:50]}")
        # Update Convex with failure
        try:
            await convex_client.update_document_status(request.document_id, "failed", str(e))
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/process-url", response_model=ProcessResponse)
async def process_url(
    http_request: Request,
    request: ProcessURLRequest,
    orchestrator: IngestionOrchestrator = Depends(get_orchestrator),
    graph_builder: GraphBuilder = Depends(get_graph_builder),
) -> ProcessResponse:
    """
    Process a URL (web page or YouTube video).

    Parses the content, chunks it, generates embeddings,
    and builds the knowledge graph.
    """
    document_id = request.document_id or str(uuid.uuid4())
    effective_user_id = _resolve_effective_user_id(http_request, request.user_id)

    try:
        # Parse the URL
        result = await orchestrator.process(request.url)

        if not result.success:
            raise HTTPException(status_code=400, detail=result.error)

        # Build knowledge graph
        document = await graph_builder.build_from_parser_result(
            result=result,
            document_id=document_id,
            filename=request.url,
            file_type=result.contents[0].content_type.value if result.contents else "web",
            user_id=effective_user_id,
        )

        return ProcessResponse(
            success=True,
            document_id=document_id,
            message="URL processed successfully",
            chunk_count=document.chunk_count,
            entity_count=document.entity_count,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"URL processing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/process-file", response_model=ProcessResponse)
async def process_file(
    file: UploadFile = File(...),
    document_id: Optional[str] = None,
    user_id: Optional[str] = None,
    orchestrator: IngestionOrchestrator = Depends(get_orchestrator),
    graph_builder: GraphBuilder = Depends(get_graph_builder),
) -> ProcessResponse:
    """
    Process an uploaded file directly.

    For testing and development - in production,
    files should go through Convex storage.
    """
    document_id = document_id or str(uuid.uuid4())

    try:
        # Check file size before reading
        file.file.seek(0, 2)  # Seek to end
        file_size = file.file.tell()
        file.file.seek(0)  # Seek back to start

        max_size = settings.max_file_size_mb * 1024 * 1024  # Convert MB to bytes
        if file_size > max_size:
            raise HTTPException(
                status_code=413,
                detail=(
                    f"File too large. Maximum size: {settings.max_file_size_mb}MB, "
                    f"got: {file_size / (1024 * 1024):.2f}MB"
                ),
            )

        # Save to temp file
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=os.path.splitext(file.filename or "")[1]
        ) as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_path = temp_file.name

        try:
            # Parse the file
            result = await orchestrator.process(temp_path)

            if not result.success:
                raise HTTPException(status_code=400, detail=result.error)

            # Get file type
            file_type = os.path.splitext(file.filename or "")[1].lstrip(".").lower()

            # Build knowledge graph
            document = await graph_builder.build_from_parser_result(
                result=result,
                document_id=document_id,
                filename=file.filename or "unknown",
                file_type=file_type,
                user_id=user_id,
            )

            return ProcessResponse(
                success=True,
                document_id=document_id,
                message=f"File {file.filename} processed successfully",
                chunk_count=document.chunk_count,
                entity_count=document.entity_count,
            )

        finally:
            # Clean up temp file
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"File processing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status/{document_id}")
async def get_processing_status(
    request: Request,
    document_id: str,
    user_id: Optional[str] = None,
    neo4j_client: Neo4jClient = Depends(get_neo4j_client),
) -> dict[str, Any]:
    """Get the processing status of a document."""
    try:
        document = await neo4j_client.get_document(document_id)

        if not document:
            raise HTTPException(status_code=404, detail="Document not found")

        effective_user_id = _resolve_effective_user_id(request, user_id)
        _ensure_document_access(document.user_id, effective_user_id)

        return {
            "document_id": document.id,
            "filename": document.filename,
            "status": document.status,
            "chunk_count": document.chunk_count,
            "entity_count": document.entity_count,
            "created_at": document.created_at.isoformat() if document.created_at else None,
            "processed_at": document.processed_at.isoformat() if document.processed_at else None,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Status query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/document/{document_id}/chunks")
async def get_document_chunks(
    request: Request,
    document_id: str,
    limit: int = 100,
    user_id: Optional[str] = None,
    neo4j_client: Neo4jClient = Depends(get_neo4j_client),
) -> list[dict[str, Any]]:
    """Get all chunks for a document."""
    try:
        document = await neo4j_client.get_document(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")

        effective_user_id = _resolve_effective_user_id(request, user_id)
        _ensure_document_access(document.user_id, effective_user_id)

        chunks = await neo4j_client.get_chunks_by_document(document_id)
        # Limit chunks for performance
        chunks = chunks[:limit]
        return [
            {
                "id": chunk.id,
                "content": chunk.content,
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
                "char_count": chunk.char_count,
                "word_count": chunk.word_count,
            }
            for chunk in chunks
        ]
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to fetch chunks: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents")
async def get_documents(
    request: Request,
    user_id: Optional[str] = None,
    limit: int = 50,
    neo4j_client: Neo4jClient = Depends(get_neo4j_client),
) -> list[dict[str, Any]]:
    """Get all documents from the knowledge graph."""
    try:
        effective_user_id = _resolve_effective_user_id(request, user_id)
        documents = await neo4j_client.get_all_documents(user_id=effective_user_id, limit=limit)
        return [
            {
                "id": doc.id,
                "document_id": doc.id,
                "_id": doc.id,  # For frontend compatibility
                "convex_document_id": doc.convex_document_id,  # Include Convex ID for sync
                "filename": doc.filename,
                "fileType": doc.file_type,
                "status": doc.status,
                "chunk_count": doc.chunk_count,
                "entity_count": doc.entity_count,
                "uploadedAt": int(doc.created_at.timestamp() * 1000) if doc.created_at else None,
                "created_at": doc.created_at.isoformat() if doc.created_at else None,
            }
            for doc in documents
        ]
    except Exception as e:
        logger.exception(f"Failed to fetch documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/document/{document_id}")
async def delete_document(
    request: Request,
    document_id: str,
    user_id: Optional[str] = None,
    convex_client: ConvexClient = Depends(get_convex_client),
    neo4j_client: Neo4jClient = Depends(get_neo4j_client),
) -> dict[str, Any]:
    """Delete a document and all its associated data from Neo4j and Convex."""
    try:
        # First, get the document to find its convex_document_id
        doc = await neo4j_client.get_document(document_id)
        effective_user_id = _resolve_effective_user_id(request, user_id)
        convex_doc_id = doc.convex_document_id if doc else None
        if doc:
            _ensure_document_access(doc.user_id, effective_user_id)

        # Delete from Neo4j
        success = await neo4j_client.delete_document(document_id)
        if not success:
            raise HTTPException(status_code=404, detail="Document not found")

        # Also delete from Convex if we have the Convex ID
        convex_deleted = False
        if convex_doc_id:
            try:
                convex_deleted = await convex_client.delete_document(convex_doc_id)
                if convex_deleted:
                    logger.info(f"Deleted document {convex_doc_id} from Convex")
            except Exception as e:
                # Log but don't fail - Neo4j deletion succeeded
                logger.warning(f"Failed to delete from Convex (non-fatal): {e}")

        return {
            "success": True,
            "message": "Document deleted successfully",
            "convex_deleted": convex_deleted,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to delete document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/documents/batch-delete")
async def delete_documents_batch(
    request: Request,
    payload: BatchDeleteRequest,
    user_id: Optional[str] = None,
    convex_client: ConvexClient = Depends(get_convex_client),
    neo4j_client: Neo4jClient = Depends(get_neo4j_client),
) -> dict[str, Any]:
    """Delete multiple documents and their associated data from Neo4j and Convex."""
    try:
        effective_user_id = _resolve_effective_user_id(request, user_id)
        # First, get all documents to find their convex_document_ids
        convex_ids = []
        for doc_id in payload.document_ids:
            doc = await neo4j_client.get_document(doc_id)
            if doc:
                _ensure_document_access(doc.user_id, effective_user_id)
            if doc and doc.convex_document_id:
                convex_ids.append(doc.convex_document_id)

        # Delete from Neo4j
        nodes_deleted = await neo4j_client.delete_documents_batch(payload.document_ids)

        # Also delete from Convex
        convex_deleted = 0
        for convex_id in convex_ids:
            try:
                if await convex_client.delete_document(convex_id):
                    convex_deleted += 1
            except Exception as e:
                logger.warning(f"Failed to delete {convex_id} from Convex: {e}")

        return {
            "success": True,
            "message": f"Successfully deleted {len(payload.document_ids)} documents",
            "nodes_deleted": nodes_deleted,
            "convex_deleted": convex_deleted,
        }
    except Exception as e:
        logger.exception(f"Failed to delete documents batch: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class WebhookDeleteRequest(BaseModel):
    """Webhook request for document deletion from Convex."""

    model_config = ConfigDict(populate_by_name=True)

    document_id: str = Field(
        ..., alias="documentId", description="Convex document ID to delete from graph"
    )


@router.post("/webhook/delete")
async def webhook_delete_document(
    request: WebhookDeleteRequest,
    raw_request: Request,
    neo4j_client: Neo4jClient = Depends(get_neo4j_client),
) -> dict[str, Any]:
    """
    Webhook endpoint for Convex to notify when a document is deleted.

    This ensures the knowledge graph stays in sync when documents
    are deleted from the Convex frontend.

    Args:
        request: Contains the Convex document ID to delete

    Returns:
        Success status and deletion details
    """
    try:
        payload = (await raw_request.body()).decode()
        signature = raw_request.headers.get("X-Webhook-Signature")
        if not _verify_webhook_signature(payload, signature):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

        success = await neo4j_client.delete_document_by_convex_id(request.document_id)
        if not success:
            # Document may not exist in graph yet (never processed) - that's OK
            logger.info(
                f"Document {request.document_id} not found in graph (may not have been processed)"
            )
            return {
                "success": True,
                "message": "Document not found in graph (may not have been processed yet)",
                "document_id": request.document_id,
            }

        logger.info(f"Deleted graph data for Convex document: {request.document_id}")
        return {
            "success": True,
            "message": "Document and associated graph data deleted successfully",
            "document_id": request.document_id,
        }
    except Exception as e:
        logger.exception(f"Failed to delete document via webhook: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class BatchWebhookDeleteRequest(BaseModel):
    """Webhook request for batch document deletion from Convex."""

    model_config = ConfigDict(populate_by_name=True)

    document_ids: list[str] = Field(
        ..., alias="documentIds", description="List of Convex document IDs to delete"
    )


@router.post("/webhook/batch-delete")
async def webhook_batch_delete_documents(
    request: BatchWebhookDeleteRequest,
    raw_request: Request,
    neo4j_client: Neo4jClient = Depends(get_neo4j_client),
) -> dict[str, Any]:
    """
    Webhook endpoint for Convex to notify when multiple documents are deleted.

    Args:
        request: Contains list of Convex document IDs to delete

    Returns:
        Success status with counts of deleted and not-found documents
    """
    try:
        payload = (await raw_request.body()).decode()
        signature = raw_request.headers.get("X-Webhook-Signature")
        if not _verify_webhook_signature(payload, signature):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

        deleted_count = 0
        not_found_count = 0

        for doc_id in request.document_ids:
            success = await neo4j_client.delete_document_by_convex_id(doc_id)
            if success:
                deleted_count += 1
            else:
                not_found_count += 1

        logger.info(f"Batch webhook delete: {deleted_count} deleted, {not_found_count} not found")
        return {
            "success": True,
            "message": f"Processed {len(request.document_ids)} documents",
            "deleted_count": deleted_count,
            "not_found_count": not_found_count,
        }
    except Exception as e:
        logger.exception(f"Failed to batch delete documents via webhook: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/supported-types", response_model=SupportedTypesResponse)
async def get_supported_types(
    orchestrator: IngestionOrchestrator = Depends(get_orchestrator),
):
    """Get list of supported file types for ingestion."""
    return SupportedTypesResponse(types=orchestrator.get_supported_types())
