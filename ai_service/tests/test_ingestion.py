"""
Unit tests for ingestion modules (orchestrator and parsers).
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path

from src.ingestion.orchestrator import IngestionOrchestrator
from src.ingestion.connectors.base import ParseResult


class TestIngestionOrchestrator:
    """Tests for IngestionOrchestrator class."""

    @pytest.fixture
    def orchestrator(self):
        """Create a test orchestrator."""
        return IngestionOrchestrator()

    @pytest.mark.asyncio
    async def test_process_file_routing(self, orchestrator, temp_dir):
        """Test that files are routed to correct parsers."""
        # Mock parsers
        orchestrator.parsers = {
            ".pdf": AsyncMock(
                parse=AsyncMock(return_value=ParseResult(content="PDF Content", metadata={}))
            )
        }

        # Create dummy file
        file_path = temp_dir / "test.pdf"
        file_path.touch()

        result = await orchestrator.process_file(file_path)

        assert result.content == "PDF Content"
        orchestrator.parsers[".pdf"].parse.assert_called_once()

    @pytest.mark.asyncio
    async def test_unsupported_file_type(self, orchestrator, temp_dir):
        """Test handling of unsupported file types."""
        file_path = temp_dir / "test.xyz"
        file_path.touch()

        with pytest.raises(ValueError, match="Unsupported file type"):
            await orchestrator.process_file(file_path)

    @pytest.mark.asyncio
    async def test_process_url(self, orchestrator):
        """Test URL processing routing."""
        # Mock web parser
        orchestrator.web_parser = AsyncMock(
            parse=AsyncMock(return_value=ParseResult(content="Web Content", metadata={}))
        )
        orchestrator.youtube_parser = AsyncMock()

        # Test generic URL
        await orchestrator.process_url("https://example.com")
        orchestrator.web_parser.parse.assert_called_once()
        orchestrator.youtube_parser.parse.assert_not_called()

        # Test YouTube URL
        orchestrator.web_parser.reset_mock()
        orchestrator.youtube_parser.parse = AsyncMock(
            return_value=ParseResult(content="Video Content", metadata={})
        )

        await orchestrator.process_url("https://youtube.com/watch?v=123")
        orchestrator.youtube_parser.parse.assert_called_once()


class TestParsers:
    """Basic tests for parser instantiations."""

    # Note: Full parser testing requires heavy mocking or actual files/dependencies
    # We verify structure here.

    def test_pdf_parser_init(self):
        from src.ingestion.connectors.pdf_parser import PDFParser

        parser = PDFParser()
        assert parser.supported_extensions == {".pdf"}

    def test_image_parser_init(self):
        from src.ingestion.connectors.image_parser import ImageParser

        parser = ImageParser()
        assert ".jpg" in parser.supported_extensions
        assert ".png" in parser.supported_extensions

    @pytest.mark.asyncio
    async def test_web_parser_mock(self):
        """Test web parser with mocked trafilatura/beautifulsoup."""
        from src.ingestion.connectors.web_parser import WebParser

        with patch("src.ingestion.connectors.web_parser.AsyncClient") as mock_client:
            # Mock successful HTML fetch
            mock_client.return_value.__aenter__.return_value.get.return_value = MagicMock(
                status_code=200, text="<html><body><p>Test Content</p></body></html>"
            )

            parser = WebParser()
            result = await parser.parse("https://example.com")

            assert "Test Content" in result.content
