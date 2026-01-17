"""
Parsers for Microsoft Office documents (Excel, PowerPoint, Word) and text files.
"""

import asyncio
import logging
from pathlib import Path

try:
    import openpyxl
    from openpyxl.utils import get_column_letter
except ImportError:
    openpyxl = None
    get_column_letter = None

try:
    from pptx import Presentation
    from pptx.util import Inches
except ImportError:
    Presentation = None
    Inches = None

try:
    from docx import Document as DocxDocument
except ImportError:
    DocxDocument = None

from .base import BaseParser, ContentType, ParsedContent, ParserResult

logger = logging.getLogger(__name__)


class ExcelParser(BaseParser):
    """Parser for Excel spreadsheets (.xlsx, .xls)."""

    supported_extensions = [".xlsx", ".xls", ".xlsm"]
    content_type = ContentType.SPREADSHEET

    async def validate(self, source: str | Path) -> bool:
        """Validate that the source is a valid Excel file."""
        if openpyxl is None:
            logger.warning("openpyxl not installed, cannot validate Excel file")
            return False

        path = Path(source)
        if not path.exists():
            return False

        # Basic extension check
        if path.suffix.lower() not in self.supported_extensions:
            return False

        return True

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse Excel file and extract text from all sheets.

        Args:
            source: Path to Excel file

        Returns:
            ParserResult with extracted text
        """
        if openpyxl is None:
            return ParserResult(success=False, error="openpyxl is required for Excel parsing")

        try:
            return await asyncio.to_thread(self._parse_sync, Path(source))
        except Exception as e:
            logger.error(f"Error parsing Excel file {source}: {e}")
            return ParserResult(success=False, error=str(e))

    def _parse_sync(self, file_path: Path) -> ParserResult:
        """Synchronous parsing logic."""
        try:
            # Load with data_only=True to get computed values, not formulas
            # Note: read_only=True prevents access to merged_cells, so we disable it
            wb = openpyxl.load_workbook(file_path, data_only=True, read_only=False)
        except Exception as e:
            raise ValueError(f"Failed to open Excel file: {e}")

        contents = []
        all_tables = []

        for sheet_name in wb.sheetnames:
            sheet = wb[sheet_name]

            # Get dimensions
            max_row = sheet.max_row or 0
            max_col = sheet.max_column or 0

            if max_row == 0 or max_col == 0:
                continue

            # Build a matrix to handle merged cells properly
            data_matrix = [[None for _ in range(max_col)] for _ in range(max_row)]

            # Handle merged cell ranges
            merged_ranges = (
                list(sheet.merged_cells.ranges) if hasattr(sheet, "merged_cells") else []
            )
            merged_cells_map = {}

            for merged_range in merged_ranges:
                # Get the value from the top-left cell
                top_left = sheet.cell(merged_range.min_row, merged_range.min_col)
                value = top_left.value

                # Map all cells in the range to this value
                for row in range(merged_range.min_row, merged_range.max_row + 1):
                    for col in range(merged_range.min_col, merged_range.max_col + 1):
                        merged_cells_map[(row, col)] = value

            # Fill the matrix
            for row_idx in range(1, max_row + 1):
                for col_idx in range(1, max_col + 1):
                    # Check if this cell is part of a merged range
                    if (row_idx, col_idx) in merged_cells_map:
                        value = merged_cells_map[(row_idx, col_idx)]
                    else:
                        cell = sheet.cell(row_idx, col_idx)
                        value = cell.value

                    if value is not None:
                        data_matrix[row_idx - 1][col_idx - 1] = str(value)
                    else:
                        data_matrix[row_idx - 1][col_idx - 1] = ""

            # Convert to markdown table format
            table_lines = []
            non_empty_rows = [row for row in data_matrix if any(cell for cell in row)]

            if non_empty_rows:
                # Determine column widths for better formatting
                col_count = len(non_empty_rows[0])

                # First row as header
                header = non_empty_rows[0]
                # Escape pipe characters
                header = [cell.replace("|", "\\|") for cell in header]
                table_lines.append("| " + " | ".join(header) + " |")
                table_lines.append("| " + " | ".join(["---"] * col_count) + " |")

                # Data rows
                for row in non_empty_rows[1:]:
                    row = [cell.replace("|", "\\|") for cell in row]
                    table_lines.append("| " + " | ".join(row) + " |")

                all_tables.append(non_empty_rows)

            if table_lines:
                full_text = f"## Sheet: {sheet_name}\n\n" + "\n".join(table_lines)
                contents.append(
                    ParsedContent(
                        content=full_text,
                        content_type=ContentType.SPREADSHEET,
                        source_path=str(file_path),
                        metadata={
                            "sheet_name": sheet_name,
                            "row_count": len(non_empty_rows),
                            "col_count": max_col,
                            "merged_cells": len(merged_ranges),
                        },
                        extracted_tables=[non_empty_rows],
                    )
                )

        wb.close()

        return ParserResult(
            success=True,
            contents=contents,
            metadata={
                "file_type": "excel",
                "sheet_count": len(wb.sheetnames),
                "table_count": len(all_tables),
            },
        )


class PowerPointParser(BaseParser):
    """Parser for PowerPoint presentations (.pptx)."""

    supported_extensions = [".pptx"]
    content_type = ContentType.PRESENTATION

    async def validate(self, source: str | Path) -> bool:
        """Validate that the source is a valid PowerPoint file."""
        if Presentation is None:
            logger.warning("python-pptx not installed, cannot validate PowerPoint file")
            return False

        path = Path(source)
        if not path.exists():
            return False

        # Basic extension check
        if path.suffix.lower() not in self.supported_extensions:
            return False

        return True

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse PowerPoint file and extract text from slides.

        Args:
            source: Path to PowerPoint file

        Returns:
            ParserResult with extracted text
        """
        if Presentation is None:
            return ParserResult(
                success=False, error="python-pptx is required for PowerPoint parsing"
            )

        try:
            return await asyncio.to_thread(self._parse_sync, Path(source))
        except Exception as e:
            logger.error(f"Error parsing PowerPoint file {source}: {e}")
            return ParserResult(success=False, error=str(e))

    def _parse_sync(self, file_path: Path) -> ParserResult:
        """Synchronous parsing logic."""
        try:
            prs = Presentation(str(file_path))
        except Exception as e:
            raise ValueError(f"Failed to open PowerPoint file: {e}")

        contents = []
        all_images = []
        all_tables = []

        for i, slide in enumerate(prs.slides):
            slide_text = []
            slide_tables = []
            slide_images = []

            # Extract title
            if slide.shapes.title and slide.shapes.title.text:
                slide_text.append(f"## {slide.shapes.title.text}")

            # Extract content from all shapes
            for shape in slide.shapes:
                # Skip title as we already handled it
                if shape == slide.shapes.title:
                    continue

                # Extract text from text frames
                if shape.has_text_frame:
                    for paragraph in shape.text_frame.paragraphs:
                        text = paragraph.text.strip()
                        if text:
                            slide_text.append(text)

                # Extract tables
                if shape.has_table:
                    table = shape.table
                    table_data = []
                    for row in table.rows:
                        row_data = []
                        for cell in row.cells:
                            cell_text = cell.text.strip() if cell.text else ""
                            row_data.append(cell_text)
                        table_data.append(row_data)

                    if table_data:
                        # Format table as markdown
                        table_md = self._format_table_as_markdown(table_data)
                        slide_text.append(f"\n{table_md}\n")
                        slide_tables.append(table_data)

                # Track images (shapes with pictures)
                if hasattr(shape, "image"):
                    try:
                        slide_images.append(
                            {
                                "slide": i + 1,
                                "content_type": shape.image.content_type,
                                "size": len(shape.image.blob),
                            }
                        )
                    except Exception:
                        pass  # Some image shapes may not have accessible blob

            # Extract notes if present
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text.strip()
                if notes:
                    slide_text.append(f"\n[Speaker Notes: {notes}]")

            if slide_text:
                full_text = "\n".join(slide_text)
                contents.append(
                    ParsedContent(
                        content=full_text,
                        content_type=ContentType.PRESENTATION,
                        source_path=str(file_path),
                        page_number=i + 1,
                        metadata={"slide_number": i + 1},
                        extracted_tables=slide_tables,
                        extracted_images=slide_images,
                    )
                )

            all_tables.extend(slide_tables)
            all_images.extend(slide_images)

        return ParserResult(
            success=True,
            contents=contents,
            metadata={
                "file_type": "powerpoint",
                "slide_count": len(prs.slides),
                "table_count": len(all_tables),
                "image_count": len(all_images),
            },
        )

    def _format_table_as_markdown(self, table_data: list[list[str]]) -> str:
        """Format a table as markdown."""
        if not table_data:
            return ""

        lines = []
        # Header row
        header = table_data[0]
        lines.append("| " + " | ".join(header) + " |")
        lines.append("| " + " | ".join(["---"] * len(header)) + " |")

        # Data rows
        for row in table_data[1:]:
            # Pad row to match header length
            while len(row) < len(header):
                row.append("")
            lines.append("| " + " | ".join(row) + " |")

        return "\n".join(lines)


class WordParser(BaseParser):
    """Parser for Word documents (.docx, .doc)."""

    supported_extensions = [".docx", ".doc"]
    content_type = ContentType.TEXT

    async def validate(self, source: str | Path) -> bool:
        """Validate that the source is a valid Word document."""
        if DocxDocument is None:
            logger.warning("python-docx not installed, cannot validate Word document")
            return False

        path = Path(source)
        if not path.exists():
            return False

        if path.suffix.lower() not in self.supported_extensions:
            return False

        return True

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse Word document and extract text, tables, and images.

        Args:
            source: Path to Word document

        Returns:
            ParserResult with extracted content
        """
        if DocxDocument is None:
            return ParserResult(
                success=False, error="python-docx is required for Word document parsing"
            )

        try:
            return await asyncio.to_thread(self._parse_sync, Path(source))
        except Exception as e:
            logger.error(f"Error parsing Word document {source}: {e}")
            return ParserResult(success=False, error=str(e))

    def _parse_sync(self, file_path: Path) -> ParserResult:
        """Synchronous parsing logic."""
        try:
            doc = DocxDocument(str(file_path))
        except Exception as e:
            raise ValueError(f"Failed to open Word document: {e}")

        contents = []
        all_tables = []
        full_text_parts = []

        # Extract document properties
        core_props = doc.core_properties
        metadata = {
            "file_type": "word",
            "title": core_props.title or "",
            "author": core_props.author or "",
            "created": str(core_props.created) if core_props.created else None,
            "modified": str(core_props.modified) if core_props.modified else None,
        }

        # Extract paragraphs with style awareness
        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue

            # Format headings appropriately
            style_name = para.style.name if para.style else ""
            if style_name.startswith("Heading"):
                try:
                    level = int(style_name.replace("Heading ", "").replace("Heading", "1"))
                    text = "#" * level + " " + text
                except ValueError:
                    text = "## " + text
            elif style_name == "Title":
                text = "# " + text

            full_text_parts.append(text)

        # Extract tables
        for table in doc.tables:
            table_data = []
            for row in table.rows:
                row_data = []
                for cell in row.cells:
                    cell_text = cell.text.strip() if cell.text else ""
                    row_data.append(cell_text)
                table_data.append(row_data)

            if table_data:
                all_tables.append(table_data)
                # Format and add to text
                table_md = self._format_table_as_markdown(table_data)
                full_text_parts.append(f"\n{table_md}\n")

        if full_text_parts:
            contents.append(
                ParsedContent(
                    content="\n\n".join(full_text_parts),
                    content_type=ContentType.TEXT,
                    source_path=str(file_path),
                    metadata=metadata,
                    extracted_tables=all_tables,
                )
            )

        metadata["table_count"] = len(all_tables)
        metadata["paragraph_count"] = len(doc.paragraphs)

        return ParserResult(
            success=True,
            contents=contents,
            metadata=metadata,
        )

    def _format_table_as_markdown(self, table_data: list[list[str]]) -> str:
        """Format a table as markdown."""
        if not table_data:
            return ""

        lines = []
        header = table_data[0]
        lines.append("| " + " | ".join(header) + " |")
        lines.append("| " + " | ".join(["---"] * len(header)) + " |")

        for row in table_data[1:]:
            while len(row) < len(header):
                row.append("")
            lines.append("| " + " | ".join(row) + " |")

        return "\n".join(lines)


class TextFileParser(BaseParser):
    """Parser for plain text files (.txt, .md, .rst, .csv, .json, .xml, etc.)."""

    supported_extensions = [
        ".txt",
        ".md",
        ".markdown",
        ".rst",
        ".csv",
        ".tsv",
        ".json",
        ".xml",
        ".yaml",
        ".yml",
        ".log",
        ".ini",
        ".cfg",
        ".html",
        ".htm",
        ".css",
        ".js",
        ".py",
        ".java",
        ".cpp",
        ".c",
        ".h",
        ".go",
        ".rs",
        ".rb",
        ".php",
        ".sh",
        ".bash",
    ]
    content_type = ContentType.TEXT

    # Extensions that should have special formatting
    CODE_EXTENSIONS = {
        ".py",
        ".java",
        ".cpp",
        ".c",
        ".h",
        ".go",
        ".rs",
        ".rb",
        ".php",
        ".sh",
        ".bash",
        ".js",
        ".css",
    }
    DATA_EXTENSIONS = {".json", ".xml", ".yaml", ".yml", ".csv", ".tsv"}

    async def validate(self, source: str | Path) -> bool:
        """Validate that the source is a valid text file."""
        path = Path(source)
        if not path.exists():
            return False

        if path.suffix.lower() not in self.supported_extensions:
            return False

        # Check file is readable as text
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                f.read(1024)  # Read first 1KB to validate
            return True
        except Exception:
            return False

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse text file and extract content.

        Args:
            source: Path to text file

        Returns:
            ParserResult with file content
        """
        try:
            return await asyncio.to_thread(self._parse_sync, Path(source))
        except Exception as e:
            logger.error(f"Error parsing text file {source}: {e}")
            return ParserResult(success=False, error=str(e))

    def _parse_sync(self, file_path: Path) -> ParserResult:
        """Synchronous parsing logic."""
        # Try different encodings
        content = None
        encoding_used = None

        for encoding in ["utf-8", "utf-16", "latin-1", "cp1252"]:
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    content = f.read()
                    encoding_used = encoding
                    break
            except UnicodeDecodeError:
                continue
            except Exception as e:
                raise ValueError(f"Failed to read file: {e}")

        if content is None:
            raise ValueError("Could not decode file with any supported encoding")

        suffix = file_path.suffix.lower()
        file_type = "text"

        # Determine file type for metadata
        if suffix in self.CODE_EXTENSIONS:
            file_type = "code"
        elif suffix in self.DATA_EXTENSIONS:
            file_type = "data"
        elif suffix in {".md", ".markdown"}:
            file_type = "markdown"
        elif suffix in {".html", ".htm"}:
            file_type = "html"
            # Strip HTML tags for cleaner extraction
            content = self._strip_html_tags(content)

        # For CSV, format as table
        if suffix in {".csv", ".tsv"}:
            content = self._format_csv_content(content, delimiter="," if suffix == ".csv" else "\t")

        metadata = {
            "file_type": file_type,
            "encoding": encoding_used,
            "size_bytes": file_path.stat().st_size,
            "line_count": content.count("\n") + 1,
            "extension": suffix,
        }

        contents = [
            ParsedContent(
                content=content,
                content_type=ContentType.TEXT,
                source_path=str(file_path),
                metadata=metadata,
            )
        ]

        return ParserResult(
            success=True,
            contents=contents,
            metadata=metadata,
        )

    def _strip_html_tags(self, html: str) -> str:
        """Remove HTML tags and extract text."""
        import re

        # Remove script and style elements
        html = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.DOTALL | re.IGNORECASE)
        # Remove HTML tags
        html = re.sub(r"<[^>]+>", " ", html)
        # Clean up whitespace
        html = re.sub(r"\s+", " ", html)
        return html.strip()

    def _format_csv_content(self, content: str, delimiter: str = ",") -> str:
        """Format CSV content as a readable table."""
        import csv
        from io import StringIO

        try:
            reader = csv.reader(StringIO(content), delimiter=delimiter)
            rows = list(reader)

            if not rows:
                return content

            # Format as markdown table
            lines = []
            header = rows[0]
            lines.append("| " + " | ".join(header) + " |")
            lines.append("| " + " | ".join(["---"] * len(header)) + " |")

            for row in rows[1:]:
                while len(row) < len(header):
                    row.append("")
                # Escape pipe characters in content
                escaped = [cell.replace("|", "\\|") for cell in row]
                lines.append("| " + " | ".join(escaped) + " |")

            return "\n".join(lines)
        except Exception:
            # If CSV parsing fails, return raw content
            return content
