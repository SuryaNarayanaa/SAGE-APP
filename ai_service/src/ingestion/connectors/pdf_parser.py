"""
PDF parser using PyMuPDF for text extraction and Camelot for tables.
Supports text, images, and table extraction with page-level tracking.
"""

import asyncio
from pathlib import Path
from typing import Optional
import logging

import fitz  # PyMuPDF
import pymupdf4llm

from .base import BaseParser, ParserResult, ParsedContent, ContentType


logger = logging.getLogger(__name__)


class PDFParser(BaseParser):
    """Parser for PDF documents."""

    supported_extensions = [".pdf"]
    content_type = ContentType.PDF

    def __init__(
        self,
        extract_images: bool = True,
        extract_tables: bool = True,
        ocr_enabled: bool = True,
        use_layout: bool = True,
    ):
        """
        Initialize PDF parser.

        Args:
            extract_images: Whether to extract embedded images
            extract_tables: Whether to extract tables
            ocr_enabled: Whether to use OCR for scanned PDFs
            use_layout: Whether to use advanced layout analysis
        """
        self.extract_images = extract_images
        self.extract_tables = extract_tables
        self.ocr_enabled = ocr_enabled
        self.use_layout = use_layout

    async def validate(self, source: str | Path) -> bool:
        """Validate that the file is a valid PDF."""
        try:
            path = Path(source)
            if not path.exists():
                return False

            # Try to open with PyMuPDF
            doc = fitz.open(str(path))
            is_valid = doc.page_count > 0
            doc.close()
            return is_valid
        except Exception as e:
            logger.error(f"PDF validation failed: {e}")
            return False

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse PDF document and extract text, images, and tables.

        Args:
            source: Path to PDF file
            **kwargs: Additional options

        Returns:
            ParserResult with page-level content
        """
        try:
            path = Path(source)
            if not await self.validate(path):
                return ParserResult(success=False, error=f"Invalid PDF file: {source}")

            # Get page-level content with layout analysis
            contents = await self._extract_by_page(path)

            # Extract document metadata
            doc = fitz.open(str(path))
            metadata = {"page_count": doc.page_count}

            dm = doc.metadata
            if dm is not None:
                metadata.update(
                    {
                        "title": dm.get("title") or "",
                        "author": dm.get("author") or "",
                        "subject": dm.get("subject") or "",
                        "keywords": dm.get("keywords") or "",
                        "creator": dm.get("creator") or "",
                        "producer": dm.get("producer") or "",
                        "creation_date": dm.get("creationDate") or "",
                        "modification_date": dm.get("modDate") or "",
                    }
                )
            doc.close()

            return ParserResult(success=True, contents=contents, metadata=metadata)

        except Exception as e:
            logger.exception(f"Error parsing PDF: {e}")
            return ParserResult(success=False, error=str(e))

    async def _extract_by_page(self, path: Path) -> list[ParsedContent]:
        """Extract content page by page using pymupdf4llm for better layout."""
        contents = []

        try:
            # pymupdf4llm can return a list of dictionaries (one per page)
            # which contains the markdown content and metadata
            pages_data = pymupdf4llm.to_markdown(
                str(path), page_chunks=True, write_images=self.extract_images
            )

            # If it's a list (page_chunks=True), process each page
            if isinstance(pages_data, list):
                for i, page_data in enumerate(pages_data):
                    text = page_data.get("text", "")
                    cleaned_text = self.clean_text(str(text))

                    if not cleaned_text:
                        continue

                    # Safe access to metadata
                    page_metadata = page_data.get("metadata")
                    if not isinstance(page_metadata, dict):
                        page_metadata = {}

                    content = ParsedContent(
                        content=cleaned_text,
                        content_type=ContentType.PDF,
                        source_path=str(path),
                        page_number=page_metadata.get("page", i + 1),
                        metadata={"char_count": len(cleaned_text), "layout": "pymupdf4llm"},
                    )
                    contents.append(content)
            else:
                # Fallback to standard page extraction if pymupdf4llm output is not as expected
                return await self._extract_by_page_standard(path)

        except Exception as e:
            logger.warning(f"pymupdf4llm failed, falling back to standard extraction: {e}")
            return await self._extract_by_page_standard(path)

        return contents

    async def _extract_by_page_standard(self, path: Path) -> list[ParsedContent]:
        """Standard page-by-page extraction fallback."""
        contents = []
        doc = fitz.open(str(path))

        for page_num in range(doc.page_count):
            page = doc[page_num]
            text = page.get_text("text")
            cleaned_text = self.clean_text(text)

            if not cleaned_text:
                continue

            content = ParsedContent(
                content=cleaned_text,
                content_type=ContentType.PDF,
                source_path=str(path),
                page_number=page_num + 1,
                metadata={"char_count": len(cleaned_text), "layout": "standard"},
            )
            contents.append(content)

        doc.close()
        return contents
