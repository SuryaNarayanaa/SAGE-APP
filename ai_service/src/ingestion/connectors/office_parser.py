"""
Parsers for Microsoft Office documents (Excel, PowerPoint, Word).
"""

import logging
from pathlib import Path
from typing import Optional
import asyncio

try:
    import openpyxl
except ImportError:
    openpyxl = None

try:
    from pptx import Presentation
except ImportError:
    Presentation = None

from .base import BaseParser, ParserResult, ParsedContent, ContentType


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
            wb = openpyxl.load_workbook(file_path, data_only=True, read_only=True)
        except Exception as e:
            raise ValueError(f"Failed to open Excel file: {e}")

        contents = []

        for sheet_name in wb.sheetnames:
            sheet = wb[sheet_name]
            sheet_text = []

            # Iterate through rows
            for row in sheet.iter_rows(values_only=True):
                # Filter out None values and join
                row_text = " | ".join(str(cell) for cell in row if cell is not None)
                if row_text.strip():
                    sheet_text.append(row_text)

            if sheet_text:
                full_text = f"# Sheet: {sheet_name}\n" + "\n".join(sheet_text)
                contents.append(
                    ParsedContent(
                        content=full_text,
                        content_type=ContentType.SPREADSHEET,
                        source_path=str(file_path),
                        metadata={"sheet_name": sheet_name}
                    )
                )
                )

        wb.close()

        return ParserResult(
            success=True,
            contents=contents,
            metadata={"file_type": "excel", "sheet_count": len(wb.sheetnames)},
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
            prs = Presentation(file_path)
        except Exception as e:
            raise ValueError(f"Failed to open PowerPoint file: {e}")

        contents = []

        for i, slide in enumerate(prs.slides):
            slide_text = []

            # Extract title
            if slide.shapes.title and slide.shapes.title.text:
                slide_text.append(f"## {slide.shapes.title.text}")

            # Extract other text
            for shape in slide.shapes:
                if not shape.has_text_frame:
                    continue

                # Skip title as we already handled it
                if shape == slide.shapes.title:
                    continue

                for paragraph in shape.text_frame.paragraphs:
                    text = paragraph.text.strip()
                    if text:
                        slide_text.append(text)

            # Extract notes if present
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text.strip()
                if notes:
                    slide_text.append(f"[Notes: {notes}]")

            if slide_text:
                full_text = "\n".join(slide_text)
                contents.append(
                    ParsedContent(
                        content=full_text,
                        content_type=ContentType.PRESENTATION,
                        source_path=str(file_path),
                        page_number=i + 1,
                        metadata={"slide_number": i + 1}
                    )
                )
                )

        return ParserResult(
            success=True,
            contents=contents,
            metadata={"file_type": "powerpoint", "slide_count": len(prs.slides)},
        )
