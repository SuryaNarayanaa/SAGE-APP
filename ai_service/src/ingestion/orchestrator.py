"""
Ingestion orchestrator that routes files to appropriate parsers.
Manages the document processing pipeline from upload to storage.
"""

import asyncio
from pathlib import Path
from typing import Optional, Type
import logging
import mimetypes

from .connectors.base import BaseParser, ParserResult, ContentType
from .connectors.pdf_parser import PDFParser
from .connectors.image_parser import ImageParser
from .connectors.audio_parser import AudioParser
from .connectors.video_parser import VideoParser
from .connectors.youtube_parser import YouTubeParser
from .connectors.web_parser import WebParser
from .connectors.office_parser import ExcelParser, PowerPointParser


logger = logging.getLogger(__name__)


class IngestionOrchestrator:
    """
    Orchestrates the document ingestion pipeline.
    Routes sources to appropriate parsers and manages processing.
    """

    def __init__(self):
        """Initialize orchestrator with all available parsers."""
        self.parsers: list[BaseParser] = [
            PDFParser(),
            ImageParser(),
            AudioParser(),
            VideoParser(),
            YouTubeParser(),
            WebParser(),
            ExcelParser(),
            PowerPointParser(),
        ]

        # Build extension to parser mapping
        self._extension_map: dict[str, BaseParser] = {}
        for parser in self.parsers:
            for ext in parser.supported_extensions:
                self._extension_map[ext] = parser

    def get_parser(self, source: str | Path) -> Optional[BaseParser]:
        """
        Get the appropriate parser for a source.

        Args:
            source: File path or URL

        Returns:
            Matching parser or None
        """
        source_str = str(source).lower()

        # Check URL-based parsers first
        for parser in self.parsers:
            if not parser.supported_extensions and parser.can_handle(source):
                return parser

        # Check file extension
        ext = Path(source_str).suffix.lower()
        if ext in self._extension_map:
            return self._extension_map[ext]

        # Try MIME type detection
        mime_type, _ = mimetypes.guess_type(source_str)
        if mime_type:
            if mime_type.startswith("image/"):
                return ImageParser()
            elif mime_type.startswith("audio/"):
                return AudioParser()
            elif mime_type.startswith("video/"):
                return VideoParser()
            elif mime_type == "application/pdf":
                return PDFParser()
            elif mime_type in [
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "application/vnd.ms-excel",
            ]:
                return ExcelParser()
            elif mime_type in [
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "application/vnd.ms-powerpoint",
            ]:
                return PowerPointParser()

        return None

    async def process(
        self, source: str | Path, parser_options: Optional[dict] = None
    ) -> ParserResult:
        """
        Process a source through the appropriate parser.

        Args:
            source: File path or URL to process
            parser_options: Optional parser-specific configuration

        Returns:
            ParserResult with parsed content
        """
        parser = self.get_parser(source)

        if not parser:
            return ParserResult(success=False, error=f"No parser available for source: {source}")

        logger.info(f"Processing {source} with {parser.__class__.__name__}")

        options = parser_options or {}
        return await parser.parse(source, **options)

    async def process_batch(
        self, sources: list[str | Path], max_concurrent: int = 5
    ) -> list[ParserResult]:
        """
        Process multiple sources concurrently.

        Args:
            sources: List of file paths or URLs
            max_concurrent: Maximum concurrent processing

        Returns:
            List of ParserResults
        """
        semaphore = asyncio.Semaphore(max_concurrent)

        async def process_with_limit(source):
            async with semaphore:
                return await self.process(source)

        tasks = [process_with_limit(source) for source in sources]
        return await asyncio.gather(*tasks)

    def get_supported_types(self) -> dict[str, list[str]]:
        """
        Get all supported content types and their extensions.

        Returns:
            Dictionary mapping content types to extensions
        """
        result = {}
        for parser in self.parsers:
            type_name = parser.content_type.value
            if parser.supported_extensions:
                result[type_name] = parser.supported_extensions
            else:
                result[type_name] = ["URL-based"]
        return result


# Singleton instance
orchestrator = IngestionOrchestrator()
