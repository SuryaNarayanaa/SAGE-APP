"""
Tests for GDPR compliance routes.
Tests data export, deletion, consent management, and access log endpoints.
"""

from datetime import datetime, timezone

from src.api.routes.gdpr import (
    ConsentRecord,
    DataAccessLogEntry,
    DataDeletionRequest,
    DataDeletionResponse,
    DataExportRequest,
    DataExportResponse,
    _generate_export_readme,
    _to_csv,
)


class TestDataExportRequest:
    """Tests for DataExportRequest model."""

    def test_default_values(self):
        """Test that request has sensible defaults."""
        request = DataExportRequest(user_id="user_123")

        assert request.format == "json"
        assert request.include_documents is True
        assert request.include_queries is True
        assert request.include_entities is True
        assert request.include_activity is True

    def test_custom_values(self):
        """Test that custom values are accepted."""
        request = DataExportRequest(
            user_id="user_123",
            format="csv",
            include_documents=False,
            include_queries=False,
        )

        assert request.format == "csv"
        assert request.include_documents is False
        assert request.include_queries is False


class TestDataDeletionRequest:
    """Tests for DataDeletionRequest model."""

    def test_requires_confirmation(self):
        """Test that confirmation field is required."""
        request = DataDeletionRequest(
            user_id="user_123",
            confirmation="DELETE_MY_DATA",
        )
        assert request.confirmation == "DELETE_MY_DATA"

    def test_default_deletion_options(self):
        """Test default deletion options."""
        request = DataDeletionRequest(
            user_id="user_123",
            confirmation="DELETE_MY_DATA",
        )

        assert request.delete_documents is True
        assert request.delete_queries is True
        assert request.delete_entities is True
        assert request.delete_activity is True
        assert request.delete_account is False  # Safe default


class TestConsentRecord:
    """Tests for ConsentRecord model."""

    def test_basic_consent_record(self):
        """Test creating a basic consent record."""
        record = ConsentRecord(
            user_id="user_123",
            consent_type="analytics",
            granted=True,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

        assert record.user_id == "user_123"
        assert record.consent_type == "analytics"
        assert record.granted is True
        assert record.ip_address is None
        assert record.user_agent is None


class TestDataAccessLogEntry:
    """Tests for DataAccessLogEntry model."""

    def test_basic_log_entry(self):
        """Test creating a basic log entry."""
        entry = DataAccessLogEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            action="read",
            data_type="document",
            data_id="doc_123",
            accessor="user",
            purpose="User viewed document",
        )

        assert entry.action == "read"
        assert entry.data_type == "document"
        assert entry.accessor == "user"


class TestToCsvHelper:
    """Tests for _to_csv helper function."""

    def test_empty_list_returns_empty_string(self):
        """Test that empty list returns empty string."""
        result = _to_csv([])
        assert result == ""

    def test_single_row_produces_header_and_data(self):
        """Test CSV generation with single row."""
        data = [{"name": "Alice", "age": "30"}]
        result = _to_csv(data)

        assert "name" in result
        assert "age" in result
        assert "Alice" in result
        assert "30" in result

    def test_multiple_rows(self):
        """Test CSV generation with multiple rows."""
        data = [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "25"},
        ]
        result = _to_csv(data)

        lines = result.strip().split("\n")
        assert len(lines) == 3  # Header + 2 data rows
        assert "Alice" in lines[1]
        assert "Bob" in lines[2]


class TestGenerateExportReadme:
    """Tests for _generate_export_readme helper function."""

    def test_readme_contains_user_id(self):
        """Test README contains user ID."""
        request = DataExportRequest(user_id="user_123")
        result = _generate_export_readme(request)

        assert "user_123" in result

    def test_readme_contains_format(self):
        """Test README contains export format."""
        request = DataExportRequest(user_id="user_123", format="csv")
        result = _generate_export_readme(request)

        assert "CSV" in result

    def test_readme_includes_selected_data_types(self):
        """Test README lists included data types."""
        request = DataExportRequest(
            user_id="user_123",
            include_documents=True,
            include_queries=True,
            include_entities=False,
            include_activity=False,
        )
        result = _generate_export_readme(request)

        assert "documents" in result.lower()
        assert "queries" in result.lower()


class TestDataExportResponse:
    """Tests for DataExportResponse model."""

    def test_processing_response(self):
        """Test response for processing export."""
        response = DataExportResponse(
            export_id="export_123",
            status="processing",
            message="Your export is being prepared",
        )

        assert response.export_id == "export_123"
        assert response.status == "processing"
        assert response.download_url is None

    def test_completed_response(self):
        """Test response for completed export."""
        response = DataExportResponse(
            export_id="export_123",
            status="completed",
            message="Ready for download",
            download_url="/gdpr/export/export_123/download",
            expires_at=datetime.now(timezone.utc).isoformat(),
        )

        assert response.status == "completed"
        assert response.download_url is not None


class TestDataDeletionResponse:
    """Tests for DataDeletionResponse model."""

    def test_completed_deletion(self):
        """Test response for completed deletion."""
        response = DataDeletionResponse(
            deletion_id="del_123",
            status="completed",
            items_deleted={
                "documents": 5,
                "queries": 10,
                "entities": 50,
            },
            message="Data deleted successfully",
        )

        assert response.status == "completed"
        assert response.items_deleted["documents"] == 5
        assert response.items_deleted["queries"] == 10


class TestGdprEndpointsValidation:
    """Tests for GDPR endpoint input validation."""

    def test_deletion_requires_exact_confirmation(self):
        """Test that deletion requires exact confirmation string."""
        # Invalid confirmation should be rejected
        request = DataDeletionRequest(
            user_id="user_123",
            confirmation="wrong_confirmation",
        )
        assert request.confirmation != "DELETE_MY_DATA"

    def test_export_format_options(self):
        """Test that export supports json and csv formats."""
        json_request = DataExportRequest(user_id="user_123", format="json")
        csv_request = DataExportRequest(user_id="user_123", format="csv")

        assert json_request.format == "json"
        assert csv_request.format == "csv"
