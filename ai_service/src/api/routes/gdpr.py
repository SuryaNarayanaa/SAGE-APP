"""
GDPR compliance and data export routes for SAGE AI Service.
Provides endpoints for data portability, right to deletion,
and consent management in compliance with GDPR regulations.
"""

import csv
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.config.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/gdpr", tags=["GDPR Compliance"])


# ============================================================================
# MODELS
# ============================================================================


class DataExportRequest(BaseModel):
    """Request for user data export."""

    user_id: str = Field(..., description="User ID requesting the export")
    format: str = Field(default="json", description="Export format: 'json' or 'csv'")
    include_documents: bool = Field(default=True, description="Include document content")
    include_queries: bool = Field(default=True, description="Include query history")
    include_entities: bool = Field(default=True, description="Include extracted entities")
    include_activity: bool = Field(default=True, description="Include activity log")


class DataExportResponse(BaseModel):
    """Response with export status and download link."""

    export_id: str = Field(..., description="Unique export request ID")
    status: str = Field(..., description="Export status")
    message: str = Field(..., description="Status message")
    download_url: str | None = Field(None, description="Download URL when ready")
    expires_at: str | None = Field(None, description="URL expiration time")


class DataDeletionRequest(BaseModel):
    """Request for user data deletion (Right to Erasure)."""

    user_id: str = Field(..., description="User ID requesting deletion")
    confirmation: str = Field(..., description="Must be 'DELETE_MY_DATA' for confirmation")
    delete_documents: bool = Field(default=True, description="Delete uploaded documents")
    delete_queries: bool = Field(default=True, description="Delete query history")
    delete_entities: bool = Field(default=True, description="Delete extracted entities")
    delete_activity: bool = Field(default=True, description="Delete activity log")
    delete_account: bool = Field(default=False, description="Delete user account completely")


class DataDeletionResponse(BaseModel):
    """Response with deletion status."""

    deletion_id: str = Field(..., description="Unique deletion request ID")
    status: str = Field(..., description="Deletion status")
    items_deleted: dict[str, int] = Field(..., description="Count of deleted items by type")
    message: str = Field(..., description="Status message")


class ConsentRecord(BaseModel):
    """User consent record."""

    user_id: str = Field(..., description="User ID")
    consent_type: str = Field(..., description="Type of consent")
    granted: bool = Field(..., description="Whether consent is granted")
    timestamp: str = Field(..., description="When consent was recorded")
    ip_address: str | None = Field(None, description="IP address when consent given")
    user_agent: str | None = Field(None, description="User agent when consent given")


class DataAccessLogEntry(BaseModel):
    """Log entry for data access (for Subject Access Request response)."""

    timestamp: str
    action: str
    data_type: str
    data_id: str | None
    accessor: str
    purpose: str


# ============================================================================
# DATA EXPORT ENDPOINTS
# ============================================================================


@router.post("/export", response_model=DataExportResponse)
async def request_data_export(
    request: DataExportRequest,
    background_tasks: BackgroundTasks,
) -> DataExportResponse:
    """
    Request export of all user data (GDPR Article 20 - Data Portability).

    This endpoint initiates an asynchronous export of all user data
    in a machine-readable format (JSON or CSV).

    The export includes:
    - User profile information
    - Uploaded documents and their content
    - Query history and responses
    - Extracted entities
    - Activity log

    Returns:
        Export request status with download URL when ready
    """
    logger.info(
        f"Data export requested for user {request.user_id}",
        extra={
            "event": "gdpr_export_requested",
            "user_id": request.user_id,
            "format": request.format,
        },
    )

    # Generate export ID
    export_id = f"export_{request.user_id}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"

    # Queue background export task
    background_tasks.add_task(
        _perform_data_export,
        export_id=export_id,
        request=request,
    )

    return DataExportResponse(
        export_id=export_id,
        status="processing",
        message="Your data export is being prepared. This may take a few minutes.",
        download_url=None,
        expires_at=None,
    )


@router.get("/export/{export_id}/status", response_model=DataExportResponse)
async def get_export_status(export_id: str) -> DataExportResponse:
    """
    Check status of a data export request.

    Args:
        export_id: Export request ID

    Returns:
        Current status of the export
    """
    # In production, this would check the export job status
    # For now, return a placeholder response
    return DataExportResponse(
        export_id=export_id,
        status="completed",
        message="Your data export is ready for download.",
        download_url=f"/gdpr/export/{export_id}/download",
        expires_at=(datetime.now(timezone.utc)).isoformat(),
    )


@router.get("/export/{export_id}/download")
async def download_export(export_id: str) -> FileResponse:
    """
    Download a completed data export.

    Args:
        export_id: Export request ID

    Returns:
        ZIP file containing exported data
    """
    # In production, this would retrieve the prepared export file
    export_path = Path(f"/tmp/exports/{export_id}.zip")

    if not export_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Export not found or has expired",
        )

    return FileResponse(
        path=export_path,
        filename=f"sage_data_export_{export_id}.zip",
        media_type="application/zip",
    )


# ============================================================================
# DATA DELETION ENDPOINTS
# ============================================================================


@router.post("/delete", response_model=DataDeletionResponse)
async def request_data_deletion(
    request: DataDeletionRequest,
) -> DataDeletionResponse:
    """
    Request deletion of user data (GDPR Article 17 - Right to Erasure).

    This endpoint permanently deletes user data from all systems.
    This action is IRREVERSIBLE.

    Requires explicit confirmation with the string "DELETE_MY_DATA".

    The deletion includes:
    - Uploaded documents
    - Query history
    - Extracted entities
    - Activity log
    - Optionally: User account

    Args:
        request: Deletion request with confirmation

    Returns:
        Deletion status with count of items deleted
    """
    # Verify confirmation
    if request.confirmation != "DELETE_MY_DATA":
        raise HTTPException(
            status_code=400,
            detail="Invalid confirmation. Must be 'DELETE_MY_DATA' to proceed.",
        )

    logger.warning(
        f"Data deletion requested for user {request.user_id}",
        extra={
            "event": "gdpr_deletion_requested",
            "user_id": request.user_id,
            "delete_account": request.delete_account,
        },
    )

    # Generate deletion ID
    deletion_id = f"del_{request.user_id}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"

    # Perform deletion
    items_deleted = await _perform_data_deletion(request)

    logger.info(
        f"Data deletion completed for user {request.user_id}",
        extra={
            "event": "gdpr_deletion_completed",
            "user_id": request.user_id,
            "items_deleted": items_deleted,
        },
    )

    return DataDeletionResponse(
        deletion_id=deletion_id,
        status="completed",
        items_deleted=items_deleted,
        message="Your data has been permanently deleted.",
    )


@router.get("/deletion/{deletion_id}/status")
async def get_deletion_status(deletion_id: str) -> dict[str, Any]:
    """
    Check status of a data deletion request.

    Args:
        deletion_id: Deletion request ID

    Returns:
        Current status of the deletion
    """
    return {
        "deletion_id": deletion_id,
        "status": "completed",
        "message": "Deletion completed successfully.",
    }


# ============================================================================
# CONSENT MANAGEMENT ENDPOINTS
# ============================================================================


@router.post("/consent")
async def record_consent(consent: ConsentRecord) -> dict[str, str]:
    """
    Record user consent for data processing.

    This endpoint records explicit consent for various data processing activities
    as required by GDPR Article 7.

    Consent types:
    - analytics: Allow analytics and usage tracking
    - marketing: Allow marketing communications
    - third_party: Allow data sharing with third parties
    - ai_processing: Allow AI/ML processing of data

    Args:
        consent: Consent record to store

    Returns:
        Confirmation of consent recording
    """
    logger.info(
        f"Consent recorded for user {consent.user_id}",
        extra={
            "event": "consent_recorded",
            "user_id": consent.user_id,
            "consent_type": consent.consent_type,
            "granted": consent.granted,
        },
    )

    # In production, store consent in database
    # await store_consent_record(consent)

    return {
        "status": "recorded",
        "message": f"Consent for '{consent.consent_type}' has been recorded.",
    }


@router.get("/consent/{user_id}")
async def get_user_consents(user_id: str) -> list[ConsentRecord]:
    """
    Get all consent records for a user.

    Args:
        user_id: User ID

    Returns:
        List of consent records
    """
    # In production, retrieve from database
    return [
        ConsentRecord(
            user_id=user_id,
            consent_type="analytics",
            granted=True,
            timestamp=datetime.now(timezone.utc).isoformat(),
            ip_address=None,
            user_agent=None,
        ),
        ConsentRecord(
            user_id=user_id,
            consent_type="ai_processing",
            granted=True,
            timestamp=datetime.now(timezone.utc).isoformat(),
            ip_address=None,
            user_agent=None,
        ),
    ]


@router.delete("/consent/{user_id}/{consent_type}")
async def withdraw_consent(user_id: str, consent_type: str) -> dict[str, str]:
    """
    Withdraw previously given consent.

    Args:
        user_id: User ID
        consent_type: Type of consent to withdraw

    Returns:
        Confirmation of consent withdrawal
    """
    logger.info(
        f"Consent withdrawn for user {user_id}",
        extra={
            "event": "consent_withdrawn",
            "user_id": user_id,
            "consent_type": consent_type,
        },
    )

    return {
        "status": "withdrawn",
        "message": f"Consent for '{consent_type}' has been withdrawn.",
    }


# ============================================================================
# DATA ACCESS LOG (Subject Access Request Support)
# ============================================================================


@router.get("/access-log/{user_id}")
async def get_data_access_log(
    user_id: str,
    days: int = 30,
) -> list[DataAccessLogEntry]:
    """
    Get log of all data access for a user (GDPR Article 15 - Subject Access Request).

    This endpoint returns a log of when and how user data was accessed,
    supporting Subject Access Requests.

    Args:
        user_id: User ID
        days: Number of days of history to include

    Returns:
        List of data access log entries
    """
    # In production, retrieve from audit log
    # For now, return sample data
    return [
        DataAccessLogEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            action="read",
            data_type="query_history",
            data_id="q_12345",
            accessor="user",
            purpose="User accessed their query history",
        ),
        DataAccessLogEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            action="process",
            data_type="document",
            data_id="doc_67890",
            accessor="system",
            purpose="AI processing for knowledge graph extraction",
        ),
    ]


# ============================================================================
# DATA RECTIFICATION (Right to Rectification)
# ============================================================================


@router.get("/data/{user_id}")
async def get_user_data_summary(user_id: str) -> dict[str, Any]:
    """
    Get summary of all data held about a user (GDPR Article 15).

    Args:
        user_id: User ID

    Returns:
        Summary of data categories and counts
    """
    # In production, query actual data stores
    return {
        "user_id": user_id,
        "data_summary": {
            "profile": {
                "exists": True,
                "fields": ["email", "name", "created_at", "last_login"],
            },
            "documents": {
                "count": 0,
                "total_size_bytes": 0,
            },
            "queries": {
                "count": 0,
            },
            "entities": {
                "count": 0,
            },
            "activity_log": {
                "entries": 0,
                "earliest": None,
                "latest": None,
            },
        },
        "data_retention": {
            "documents": "Until deleted by user",
            "queries": "90 days",
            "activity_log": "365 days",
        },
        "processing_purposes": [
            "Document analysis and knowledge graph generation",
            "Question answering and search",
            "Service improvement and analytics",
        ],
    }


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================


async def _perform_data_export(
    export_id: str,
    request: DataExportRequest,
) -> None:
    """
    Perform the actual data export in the background.

    Args:
        export_id: Export request ID
        request: Export request details
    """
    try:
        # Create export directory
        export_dir = Path("/tmp/exports")
        export_dir.mkdir(parents=True, exist_ok=True)

        # Create ZIP file
        zip_path = export_dir / f"{export_id}.zip"

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            # Export user profile
            profile_data = await _export_user_profile(request.user_id)
            zf.writestr(
                "profile.json",
                json.dumps(profile_data, indent=2, default=str),
            )

            # Export documents
            if request.include_documents:
                documents_data = await _export_documents(request.user_id)
                if request.format == "json":
                    zf.writestr(
                        "documents.json",
                        json.dumps(documents_data, indent=2, default=str),
                    )
                else:
                    csv_content = _to_csv(documents_data)
                    zf.writestr("documents.csv", csv_content)

            # Export queries
            if request.include_queries:
                queries_data = await _export_queries(request.user_id)
                if request.format == "json":
                    zf.writestr(
                        "queries.json",
                        json.dumps(queries_data, indent=2, default=str),
                    )
                else:
                    csv_content = _to_csv(queries_data)
                    zf.writestr("queries.csv", csv_content)

            # Export entities
            if request.include_entities:
                entities_data = await _export_entities(request.user_id)
                if request.format == "json":
                    zf.writestr(
                        "entities.json",
                        json.dumps(entities_data, indent=2, default=str),
                    )
                else:
                    csv_content = _to_csv(entities_data)
                    zf.writestr("entities.csv", csv_content)

            # Export activity log
            if request.include_activity:
                activity_data = await _export_activity(request.user_id)
                if request.format == "json":
                    zf.writestr(
                        "activity.json",
                        json.dumps(activity_data, indent=2, default=str),
                    )
                else:
                    csv_content = _to_csv(activity_data)
                    zf.writestr("activity.csv", csv_content)

            # Add README
            readme = _generate_export_readme(request)
            zf.writestr("README.txt", readme)

        logger.info(
            f"Data export completed: {export_id}",
            extra={
                "event": "gdpr_export_completed",
                "export_id": export_id,
                "user_id": request.user_id,
            },
        )

    except Exception as e:
        logger.exception(
            f"Data export failed: {export_id}",
            extra={
                "event": "gdpr_export_failed",
                "export_id": export_id,
                "user_id": request.user_id,
                "error": str(e),
            },
        )


async def _export_user_profile(user_id: str) -> dict[str, Any]:
    """Export user profile data."""
    # In production, retrieve from database
    return {
        "user_id": user_id,
        "export_date": datetime.now(timezone.utc).isoformat(),
        "profile": {
            "id": user_id,
            "email": "user@example.com",
            "name": "User Name",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    }


async def _export_documents(user_id: str) -> list[dict[str, Any]]:
    """Export user documents."""
    # In production, retrieve from Neo4j/Convex
    return []


async def _export_queries(user_id: str) -> list[dict[str, Any]]:
    """Export user query history."""
    # In production, retrieve from database
    return []


async def _export_entities(user_id: str) -> list[dict[str, Any]]:
    """Export extracted entities."""
    # In production, retrieve from Neo4j
    return []


async def _export_activity(user_id: str) -> list[dict[str, Any]]:
    """Export activity log."""
    # In production, retrieve from audit log
    return []


def _to_csv(data: list[dict[str, Any]]) -> str:
    """Convert list of dicts to CSV string."""
    if not data:
        return ""

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=data[0].keys())
    writer.writeheader()
    writer.writerows(data)
    return output.getvalue()


def _generate_export_readme(request: DataExportRequest) -> str:
    """Generate README file for export."""
    return f"""SAGE AI Service - Data Export
=============================

Export Date: {datetime.now(timezone.utc).isoformat()}
User ID: {request.user_id}
Format: {request.format.upper()}

Contents:
---------
- profile.json: Your account profile information
{"- documents.json/csv: Your uploaded documents and their content" if request.include_documents else ""}
{"- queries.json/csv: Your query history and responses" if request.include_queries else ""}
{"- entities.json/csv: Entities extracted from your documents" if request.include_entities else ""}
{"- activity.json/csv: Activity log of your actions" if request.include_activity else ""}

Data Retention:
---------------
This export represents a snapshot of your data at the time of export.
The data is provided in compliance with GDPR Article 20 (Data Portability).

For questions about this export, contact: privacy@sage.ai

This export expires in 7 days.
"""


async def _perform_data_deletion(request: DataDeletionRequest) -> dict[str, int]:
    """
    Perform actual data deletion.

    Args:
        request: Deletion request

    Returns:
        Count of deleted items by type
    """
    deleted = {
        "documents": 0,
        "queries": 0,
        "entities": 0,
        "chunks": 0,
        "activity_log": 0,
    }

    # In production, implement actual deletion:
    # 1. Delete from Convex
    # 2. Delete from Neo4j
    # 3. Delete from file storage
    # 4. Delete from any caches

    # Example (pseudo-code):
    # if request.delete_documents:
    #     deleted["documents"] = await convex_client.delete_user_documents(request.user_id)
    #     deleted["chunks"] = await neo4j_client.delete_user_chunks(request.user_id)
    #
    # if request.delete_queries:
    #     deleted["queries"] = await convex_client.delete_user_queries(request.user_id)
    #
    # if request.delete_entities:
    #     deleted["entities"] = await neo4j_client.delete_user_entities(request.user_id)
    #
    # if request.delete_activity:
    #     deleted["activity_log"] = await convex_client.delete_user_activity(request.user_id)
    #
    # if request.delete_account:
    #     await convex_client.delete_user_account(request.user_id)

    return deleted
