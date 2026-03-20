"""
PDF parser using PyMuPDF for text extraction and OpenRouter Vision for OCR.
Supports text, images, and table extraction with page-level tracking.
Uses FREE OpenRouter Molmo2 8B vision model for scanned PDF OCR.
"""

import logging
import re
from pathlib import Path

try:
    import fitz  # PyMuPDF
    import pymupdf4llm

    _pdf_dependencies_available = True
except ImportError:
    fitz = None  # type: ignore
    pymupdf4llm = None  # type: ignore
    _pdf_dependencies_available = False

from ...config.settings import settings
from .base import BaseParser, ContentType, ParsedContent, ParserResult

logger = logging.getLogger(__name__)


class PDFParser(BaseParser):
    """Parser for PDF documents with OCR support for scanned PDFs."""

    supported_extensions = [".pdf"]
    content_type = ContentType.PDF

    # Patterns that indicate image-only/scanned content (not real text)
    IMAGE_PATTERN = re.compile(
        r"^!\[.*?\]\(.*?\.(png|jpg|jpeg|gif|webp|bmp|tiff)\)$", re.IGNORECASE
    )

    # Minimum text ratio to consider extraction successful
    MIN_TEXT_RATIO = 0.1  # At least 10% of pages should have real text

    def __init__(
        self,
        extract_images: bool = True,
        extract_tables: bool = True,
        ocr_enabled: bool = True,
        use_layout: bool = True,
        ocr_dpi: int = 150,
    ):
        """
        Initialize PDF parser.

        Args:
            extract_images: Whether to extract embedded images
            extract_tables: Whether to extract tables
            ocr_enabled: Whether to use OCR for scanned PDFs (via OpenRouter vision)
            use_layout: Whether to use advanced layout analysis
            ocr_dpi: DPI for rendering pages for OCR (higher = better quality)
        """
        self.extract_images = extract_images
        self.extract_tables = extract_tables
        self.ocr_enabled = ocr_enabled
        self.use_layout = use_layout
        self.ocr_dpi = ocr_dpi

    async def validate(self, source: str | Path) -> bool:
        """Validate that the file is a valid PDF."""
        if not _pdf_dependencies_available:
            return False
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
        Automatically uses OCR for scanned/image-based PDFs.

        Args:
            source: Path to PDF file
            **kwargs: Additional options

        Returns:
            ParserResult with page-level content
        """
        if not _pdf_dependencies_available:
            return ParserResult(success=False, error="PDF dependencies are not installed")

        try:
            path = Path(source)
            if not await self.validate(path):
                return ParserResult(success=False, error=f"Invalid PDF file: {source}")

            # First, try standard text extraction
            contents = await self._extract_by_page(path)

            # Check if extraction returned mostly image references (scanned PDF)
            if self.ocr_enabled and self._needs_ocr(contents):
                logger.info(f"PDF appears to be scanned/image-based, using vision OCR: {path}")
                ocr_contents = await self._extract_with_ocr(path)
                if ocr_contents:
                    contents = ocr_contents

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

    def _needs_ocr(self, contents: list[ParsedContent]) -> bool:
        """
        Check if extracted content appears to be from a scanned PDF.

        Indicators of scanned/image-based PDF:
        - Most content is just image references (![...](...png))
        - Very little actual text extracted
        - Text contains mostly image file patterns
        """
        if not contents:
            return True  # No content extracted, likely needs OCR

        total_pages = len(contents)
        pages_with_real_text = 0

        for content in contents:
            text = content.content.strip()

            # Skip if empty
            if not text:
                continue

            # Check if content is mostly image references
            lines = text.split("\n")
            image_lines = 0
            text_lines = 0

            for line in lines:
                line = line.strip()
                if not line:
                    continue
                # Check if line is an image reference
                if self.IMAGE_PATTERN.match(line):
                    image_lines += 1
                elif len(line) > 10:  # Meaningful text line
                    text_lines += 1

            # Page has real text if more text lines than image lines
            if text_lines > image_lines and text_lines > 2:
                pages_with_real_text += 1

        # Need OCR if less than 10% of pages have real text
        text_ratio = pages_with_real_text / max(total_pages, 1)
        needs_ocr = text_ratio < self.MIN_TEXT_RATIO

        if needs_ocr:
            logger.info(
                f"PDF OCR check: {pages_with_real_text}/{total_pages} pages have real text "
                f"(ratio: {text_ratio:.2%}), needs OCR: {needs_ocr}"
            )

        return needs_ocr

    async def _extract_with_ocr(self, path: Path) -> list[ParsedContent]:
        """
        Extract text using OpenRouter vision model OCR.
        Uses the FREE Molmo2 8B vision model.
        """
        from ...generation.openrouter_client import OpenRouterClient

        # Check if OpenRouter API key is configured
        if not settings.openrouter_api_key:
            logger.warning("OpenRouter API key not configured, cannot use vision OCR")
            return []

        contents = []
        client = OpenRouterClient()

        try:
            # Use the vision OCR method
            ocr_results = await client.extract_text_from_pdf(
                pdf_path=path,
                dpi=self.ocr_dpi,
            )

            for result in ocr_results:
                text = result.get("text", "").strip()
                if not text or result.get("error"):
                    continue

                cleaned_text = self.clean_text(text)
                if not cleaned_text:
                    continue

                content = ParsedContent(
                    content=cleaned_text,
                    content_type=ContentType.PDF,
                    source_path=str(path),
                    page_number=result.get("page", 1),
                    metadata={
                        "char_count": len(cleaned_text),
                        "layout": "vision_ocr",
                        "ocr_model": settings.openrouter_vision_model,
                    },
                )
                contents.append(content)

            logger.info(f"Vision OCR extracted text from {len(contents)} pages")

        except Exception as e:
            logger.error(f"Vision OCR failed: {e}")
        finally:
            await client.close()

        return contents
