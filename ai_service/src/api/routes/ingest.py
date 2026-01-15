"""
Ingestion API routes for document processing.
Handles file upload, processing triggers, and status queries.
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, BackgroundTasks
from pydantic import BaseModel, Field
import logging
import uuid
import tempfile
import os

from ...ingestion.orchestrator import orchestrator
from ...knowledge_graph.graph_builder import graph_builder
from ...knowledge_graph.neo4j_client import neo4j_client


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ingest", tags=["ingestion"])


class ProcessRequest(BaseModel):
    """Request to process a file from Convex storage."""

    storage_id: str = Field(..., description="Convex file storage ID")
    document_id: str = Field(..., description="Convex document ID")
    filename: str = Field(..., description="Original filename")
    file_type: str = Field(..., description="File type")
    callback_url: Optional[str] = Field(
        None, description="Webhook URL for completion callback"
    )


class ProcessURLRequest(BaseModel):
    """Request to process a URL."""

    url: str = Field(..., description="URL to process (web page or YouTube)")
    document_id: Optional[str] = Field(
        None, description="Document ID (generated if not provided)"
    )


class ProcessResponse(BaseModel):
    """Response from processing request."""

    success: bool
    document_id: str
    message: str
    chunk_count: int = 0
    entity_count: int = 0


class SupportedTypesResponse(BaseModel):
    """Response with supported file types."""

    types: dict


@router.post("/process", response_model=ProcessResponse)
async def process_document(request: ProcessRequest, background_tasks: BackgroundTasks):
    """
    Process a document from Convex storage.

    This endpoint is called by Convex HTTP actions to trigger
    AI processing of uploaded documents.
    """
    logger.info(f"Processing document: {request.filename}")

    try:
        # TODO: Download file from Convex storage
        # For now, this is a placeholder - actual implementation
        # would fetch from Convex using the storage_id

        # Process the file
        # In production, this would download from Convex first
        # result = await orchestrator.process(file_path)

        return ProcessResponse(
            success=True,
            document_id=request.document_id,
            message=f"Document {request.filename} queued for processing",
            chunk_count=0,
            entity_count=0,
        )

    except Exception as e:
        logger.exception(f"Processing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/process-url", response_model=ProcessResponse)
async def process_url(request: ProcessURLRequest):
    """
    Process a URL (web page or YouTube video).

    Parses the content, chunks it, generates embeddings,
    and builds the knowledge graph.
    """
    document_id = request.document_id or str(uuid.uuid4())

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
            file_type=result.contents[0].content_type.value
            if result.contents
            else "web",
        )

        return ProcessResponse(
            success=True,
            document_id=document_id,
            message=f"URL processed successfully",
            chunk_count=document.chunk_count,
            entity_count=document.entity_count,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"URL processing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/process-file", response_model=ProcessResponse)
async def process_file(file: UploadFile = File(...), document_id: Optional[str] = None):
    """
    Process an uploaded file directly.

    For testing and development - in production,
    files should go through Convex storage.
    """
    document_id = document_id or str(uuid.uuid4())

    try:
        # Save to temp file
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=os.path.splitext(file.filename)[1]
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
            file_type = os.path.splitext(file.filename)[1].lstrip(".").lower()

            # Build knowledge graph
            document = await graph_builder.build_from_parser_result(
                result=result,
                document_id=document_id,
                filename=file.filename,
                file_type=file_type,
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
async def get_processing_status(document_id: str):
    """Get the processing status of a document."""
    try:
        document = await neo4j_client.get_document(document_id)

        if not document:
            raise HTTPException(status_code=404, detail="Document not found")

        return {
            "document_id": document.id,
            "filename": document.filename,
            "status": document.status,
            "chunk_count": document.chunk_count,
            "entity_count": document.entity_count,
            "created_at": document.created_at.isoformat()
            if document.created_at
            else None,
            "processed_at": document.processed_at.isoformat()
            if document.processed_at
            else None,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Status query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/supported-types", response_model=SupportedTypesResponse)
async def get_supported_types():
    """Get list of supported file types for ingestion."""
    return SupportedTypesResponse(types=orchestrator.get_supported_types())
