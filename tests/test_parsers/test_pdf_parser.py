import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from pathlib import Path
from src.ingestion.connectors.pdf_parser import PDFParser
from src.ingestion.connectors.base import ParserResult, ContentType


@pytest.fixture
def parser():
    return PDFParser()


@pytest.mark.asyncio
async def test_validate_file_exists(parser):
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("fitz.open") as mock_open,
    ):
        mock_doc = MagicMock()
        mock_doc.page_count = 5
        mock_open.return_value = mock_doc

        is_valid = await parser.validate("dummy.pdf")
        assert is_valid is True
        mock_open.assert_called_once()
        mock_doc.close.assert_called_once()


@pytest.mark.asyncio
async def test_validate_file_not_exists(parser):
    with patch("pathlib.Path.exists", return_value=False):
        is_valid = await parser.validate("dummy.pdf")
        assert is_valid is False


@pytest.mark.asyncio
async def test_validate_invalid_pdf(parser):
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("fitz.open", side_effect=Exception("Invalid PDF")),
    ):
        is_valid = await parser.validate("dummy.pdf")
        assert is_valid is False


@pytest.mark.asyncio
async def test_parse_success_pymupdf4llm(parser):
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("fitz.open") as mock_fitz_open,
        patch("pymupdf4llm.to_markdown") as mock_to_markdown,
    ):
        # Mock validation
        mock_doc = MagicMock()
        mock_doc.page_count = 2
        mock_doc.metadata = {"title": "Test PDF"}
        mock_fitz_open.return_value = mock_doc

        # Mock content extraction
        mock_to_markdown.return_value = [
            {"text": "Page 1 content", "metadata": {"page": 1}},
            {"text": "Page 2 content", "metadata": {"page": 2}},
        ]

        result = await parser.parse("dummy.pdf")

        assert result.success is True
        assert len(result.contents) == 2
        assert result.contents[0].content == "Page 1 content"
        assert result.contents[0].page_number == 1
        assert result.metadata["title"] == "Test PDF"


@pytest.mark.asyncio
async def test_parse_fallback_standard(parser):
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("fitz.open") as mock_fitz_open,
        patch("pymupdf4llm.to_markdown", side_effect=Exception("LLM fail")),
    ):
        # Mock validation & standard extraction
        mock_doc = MagicMock()
        mock_doc.page_count = 1
        mock_page = MagicMock()
        mock_page.get_text.return_value = "Standard extraction content"
        mock_doc.__getitem__.return_value = mock_page

        mock_fitz_open.return_value = mock_doc

        result = await parser.parse("dummy.pdf")

        assert result.success is True
        assert len(result.contents) == 1
        assert result.contents[0].content == "Standard extraction content"
        assert result.contents[0].metadata["layout"] == "standard"


def test_needs_ocr_true(parser):
    # Case 1: Empty contents
    assert parser._needs_ocr([]) is True

    # Case 2: Only image references
    content = MagicMock()
    content.content = "![image](img.png)"
    assert parser._needs_ocr([content]) is True


def test_needs_ocr_false(parser):
    content = MagicMock()
    # Needs > 2 lines of text > 10 chars each
    content.content = "This is a long enough line 1.\nThis is a long enough line 2.\nThis is a long enough line 3."
    assert parser._needs_ocr([content]) is False
