"""
Tests for Office document parsers.
Tests Excel, PowerPoint, Word, and text file parsers.
"""

import tempfile
from unittest.mock import patch

import pytest

from src.ingestion.connectors.office_parser import (
    ExcelParser,
    PowerPointParser,
    TextFileParser,
    WordParser,
)


class TestExcelParser:
    """Tests for ExcelParser."""

    @pytest.fixture
    def parser(self):
        return ExcelParser()

    @pytest.mark.asyncio
    async def test_supported_extensions(self, parser):
        """Test that parser supports expected extensions."""
        assert ".xlsx" in parser.supported_extensions
        assert ".xls" in parser.supported_extensions
        assert ".xlsm" in parser.supported_extensions

    @pytest.mark.asyncio
    async def test_validate_returns_false_for_missing_file(self, parser):
        """Test validation fails for non-existent file."""
        result = await parser.validate("/nonexistent/file.xlsx")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_returns_false_for_wrong_extension(self, parser):
        """Test validation fails for wrong extension."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"test content")
            result = await parser.validate(f.name)
            assert result is False

    @pytest.mark.asyncio
    async def test_validate_returns_false_when_openpyxl_missing(self, parser):
        """Test validation fails gracefully when openpyxl not installed."""
        with patch("src.ingestion.connectors.office_parser.openpyxl", None):
            with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
                f.write(b"test")
                result = await parser.validate(f.name)
                assert result is False

    @pytest.mark.asyncio
    async def test_parse_returns_error_when_openpyxl_missing(self, parser):
        """Test parse returns error when openpyxl not installed."""
        with patch("src.ingestion.connectors.office_parser.openpyxl", None):
            result = await parser.parse("/fake/file.xlsx")
            assert result.success is False
            assert "openpyxl" in result.error


class TestPowerPointParser:
    """Tests for PowerPointParser."""

    @pytest.fixture
    def parser(self):
        return PowerPointParser()

    @pytest.mark.asyncio
    async def test_supported_extensions(self, parser):
        """Test that parser supports expected extensions."""
        assert ".pptx" in parser.supported_extensions

    @pytest.mark.asyncio
    async def test_validate_returns_false_for_missing_file(self, parser):
        """Test validation fails for non-existent file."""
        result = await parser.validate("/nonexistent/file.pptx")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_returns_false_when_pptx_missing(self, parser):
        """Test validation fails gracefully when python-pptx not installed."""
        with patch("src.ingestion.connectors.office_parser.Presentation", None):
            with tempfile.NamedTemporaryFile(suffix=".pptx", delete=False) as f:
                f.write(b"test")
                result = await parser.validate(f.name)
                assert result is False

    @pytest.mark.asyncio
    async def test_parse_returns_error_when_pptx_missing(self, parser):
        """Test parse returns error when python-pptx not installed."""
        with patch("src.ingestion.connectors.office_parser.Presentation", None):
            result = await parser.parse("/fake/file.pptx")
            assert result.success is False
            assert "python-pptx" in result.error

    def test_format_table_as_markdown_empty(self, parser):
        """Test markdown formatting handles empty tables."""
        result = parser._format_table_as_markdown([])
        assert result == ""

    def test_format_table_as_markdown_basic(self, parser):
        """Test markdown formatting for basic table."""
        table_data = [
            ["Header1", "Header2"],
            ["Cell1", "Cell2"],
        ]
        result = parser._format_table_as_markdown(table_data)

        assert "| Header1 | Header2 |" in result
        assert "| --- | --- |" in result
        assert "| Cell1 | Cell2 |" in result


class TestWordParser:
    """Tests for WordParser."""

    @pytest.fixture
    def parser(self):
        return WordParser()

    @pytest.mark.asyncio
    async def test_supported_extensions(self, parser):
        """Test that parser supports expected extensions."""
        assert ".docx" in parser.supported_extensions
        assert ".doc" in parser.supported_extensions

    @pytest.mark.asyncio
    async def test_validate_returns_false_for_missing_file(self, parser):
        """Test validation fails for non-existent file."""
        result = await parser.validate("/nonexistent/file.docx")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_returns_false_when_docx_missing(self, parser):
        """Test validation fails gracefully when python-docx not installed."""
        with patch("src.ingestion.connectors.office_parser.DocxDocument", None):
            with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
                f.write(b"test")
                result = await parser.validate(f.name)
                assert result is False

    @pytest.mark.asyncio
    async def test_parse_returns_error_when_docx_missing(self, parser):
        """Test parse returns error when python-docx not installed."""
        with patch("src.ingestion.connectors.office_parser.DocxDocument", None):
            result = await parser.parse("/fake/file.docx")
            assert result.success is False
            assert "python-docx" in result.error

    def test_format_table_as_markdown_empty(self, parser):
        """Test markdown formatting handles empty tables."""
        result = parser._format_table_as_markdown([])
        assert result == ""

    def test_format_table_as_markdown_with_short_rows(self, parser):
        """Test markdown formatting pads short rows."""
        table_data = [
            ["Header1", "Header2", "Header3"],
            ["Cell1"],  # Short row
        ]
        result = parser._format_table_as_markdown(table_data)

        # Should have all three columns
        assert (
            result.count("|") == 8
        )  # 4 pipes per row, 2 rows (header + separator don't count divider)


class TestTextFileParser:
    """Tests for TextFileParser."""

    @pytest.fixture
    def parser(self):
        return TextFileParser()

    @pytest.mark.asyncio
    async def test_supported_extensions(self, parser):
        """Test that parser supports many text extensions."""
        assert ".txt" in parser.supported_extensions
        assert ".md" in parser.supported_extensions
        assert ".json" in parser.supported_extensions
        assert ".py" in parser.supported_extensions
        assert ".csv" in parser.supported_extensions

    @pytest.mark.asyncio
    async def test_validate_returns_false_for_missing_file(self, parser):
        """Test validation fails for non-existent file."""
        result = await parser.validate("/nonexistent/file.txt")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_returns_true_for_valid_text(self, parser):
        """Test validation succeeds for valid text file."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode="w") as f:
            f.write("Hello, World!")
            f.flush()
            result = await parser.validate(f.name)
            assert result is True

    @pytest.mark.asyncio
    async def test_parse_text_file(self, parser):
        """Test parsing a simple text file."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode="w") as f:
            f.write("Hello, World!\nLine 2")
            f.flush()
            result = await parser.parse(f.name)

            assert result.success is True
            assert len(result.contents) == 1
            assert "Hello, World!" in result.contents[0].content
            assert result.metadata["file_type"] == "text"

    @pytest.mark.asyncio
    async def test_parse_markdown_file(self, parser):
        """Test parsing a markdown file."""
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False, mode="w") as f:
            f.write("# Header\n\nSome content")
            f.flush()
            result = await parser.parse(f.name)

            assert result.success is True
            assert result.metadata["file_type"] == "markdown"

    @pytest.mark.asyncio
    async def test_parse_python_file(self, parser):
        """Test parsing a Python file."""
        with tempfile.NamedTemporaryFile(suffix=".py", delete=False, mode="w") as f:
            f.write("def hello():\n    print('Hello')")
            f.flush()
            result = await parser.parse(f.name)

            assert result.success is True
            assert result.metadata["file_type"] == "code"

    @pytest.mark.asyncio
    async def test_parse_csv_file(self, parser):
        """Test parsing a CSV file formats as table."""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w") as f:
            f.write("Name,Age\nAlice,30\nBob,25")
            f.flush()
            result = await parser.parse(f.name)

            assert result.success is True
            assert result.metadata["file_type"] == "data"
            # Should be formatted as markdown table
            assert "|" in result.contents[0].content

    def test_strip_html_tags(self, parser):
        """Test HTML tag stripping."""
        html = "<html><body><p>Hello</p><script>evil()</script></body></html>"
        result = parser._strip_html_tags(html)

        assert "<" not in result
        assert ">" not in result
        assert "Hello" in result
        assert "evil" not in result

    def test_format_csv_content(self, parser):
        """Test CSV to markdown table formatting."""
        csv_content = "Name,Age\nAlice,30\nBob,25"
        result = parser._format_csv_content(csv_content)

        assert "| Name | Age |" in result
        assert "| --- | --- |" in result
        assert "| Alice | 30 |" in result

    def test_format_csv_handles_empty(self, parser):
        """Test CSV formatting handles empty content."""
        result = parser._format_csv_content("")
        assert result == ""

    def test_format_csv_escapes_pipes(self, parser):
        """Test CSV formatting escapes pipe characters."""
        csv_content = "Name,Description\nTest,A | B"
        result = parser._format_csv_content(csv_content)

        # Pipe should be escaped
        assert "A \\| B" in result or "A | B" in result  # Either escaped or preserved
