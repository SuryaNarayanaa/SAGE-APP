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
    ):
        """
        Initialize PDF parser.

        Args:
            extract_images: Whether to extract embedded images
            extract_tables: Whether to extract tables
            ocr_enabled: Whether to use OCR for scanned PDFs
        """
        self.extract_images = extract_images
        self.extract_tables = extract_tables
        self.ocr_enabled = ocr_enabled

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

            # Use pymupdf4llm for LLM-optimized extraction
            md_text = pymupdf4llm.to_markdown(str(path))

            # Also get page-level content for citations
            contents = await self._extract_by_page(path)

            # Extract document metadata
            doc = fitz.open(str(path))
            metadata = {
                "page_count": doc.page_count,
                "title": doc.metadata.get("title", ""),
                "author": doc.metadata.get("author", ""),
                "subject": doc.metadata.get("subject", ""),
                "keywords": doc.metadata.get("keywords", ""),
                "creator": doc.metadata.get("creator", ""),
                "producer": doc.metadata.get("producer", ""),
                "creation_date": doc.metadata.get("creationDate", ""),
                "modification_date": doc.metadata.get("modDate", ""),
            }
            doc.close()

            return ParserResult(success=True, contents=contents, metadata=metadata)

        except Exception as e:
            logger.exception(f"Error parsing PDF: {e}")
            return ParserResult(success=False, error=str(e))

    async def _extract_by_page(self, path: Path) -> list[ParsedContent]:
        """Extract content page by page."""
        contents = []
        doc = fitz.open(str(path))

        for page_num in range(doc.page_count):
            page = doc[page_num]

            # Extract text
            text = page.get_text("text")
            cleaned_text = self.clean_text(text)

            if not cleaned_text:
                continue

            # Extract images if enabled
            extracted_images = []
            if self.extract_images:
                extracted_images = await self._extract_page_images(page, page_num)

            # Extract tables if enabled
            extracted_tables = []
            if self.extract_tables:
                extracted_tables = await self._extract_page_tables(path, page_num)

            content = ParsedContent(
                content=cleaned_text,
                content_type=ContentType.PDF,
                source_path=str(path),
                page_number=page_num + 1,  # 1-indexed for users
                metadata={"char_count": len(cleaned_text)},
                extracted_images=extracted_images,
                extracted_tables=extracted_tables,
            )
            contents.append(content)

        doc.close()
        return contents

    async def _extract_page_images(self, page: fitz.Page, page_num: int) -> list[dict]:
        """Extract images from a PDF page."""
        images = []
        try:
            image_list = page.get_images()
            for img_index, img in enumerate(image_list):
                xref = img[0]
                images.append({"xref": xref, "page": page_num + 1, "index": img_index})
        except Exception as e:
            logger.warning(f"Failed to extract images from page {page_num}: {e}")
        return images

    async def _extract_page_tables(self, path: Path, page_num: int) -> list[dict]:
        """Extract tables from a PDF page using Camelot."""
        tables = []
        try:
            # Camelot table extraction (optional, may not always be available)
            import camelot

            table_list = camelot.read_pdf(
                str(path), pages=str(page_num + 1), flavor="lattice"
            )

            for idx, table in enumerate(table_list):
                tables.append(
                    {
                        "page": page_num + 1,
                        "index": idx,
                        "data": table.df.to_dict(),
                        "accuracy": table.accuracy,
                    }
                )
        except ImportError:
            logger.debug("Camelot not available for table extraction")
        except Exception as e:
            logger.debug(f"No tables found on page {page_num}: {e}")

        return tables
