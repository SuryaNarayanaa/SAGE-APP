"""
Ingestion orchestrator that routes files to appropriate parsers.
Manages the document processing pipeline from upload to storage.
"""

import asyncio
import logging
import mimetypes
from pathlib import Path

from .connectors.base import BaseParser, ParserResult

try:
    from .connectors.image_parser import ImageParser

    _image_available = True
except ImportError:
    ImageParser = None  # type: ignore
    _image_available = False

try:
    from .connectors.pdf_parser import PDFParser

    _pdf_available = True
except ImportError:
    PDFParser = None  # type: ignore
    _pdf_available = False

try:
    from .connectors.web_parser import WebParser

    _web_available = True
except ImportError:
    WebParser = None  # type: ignore
    _web_available = False

# Optional parsers that may have dependency issues on Python 3.14
try:
    from .connectors.audio_parser import AudioParser

    _audio_available = True
except ImportError:
    AudioParser = None  # type: ignore
    _audio_available = False

try:
    from .connectors.video_parser import VideoParser

    _video_available = True
except ImportError:
    VideoParser = None  # type: ignore
    _video_available = False

try:
    from .connectors.youtube_parser import YouTubeParser

    _youtube_available = True
except ImportError:
    YouTubeParser = None  # type: ignore
    _youtube_available = False

try:
    from .connectors.office_parser import ExcelParser, PowerPointParser, TextFileParser, WordParser

    _office_available = True
except ImportError:
    ExcelParser = None  # type: ignore
    PowerPointParser = None  # type: ignore
    WordParser = None  # type: ignore
    TextFileParser = None  # type: ignore
    _office_available = False


logger = logging.getLogger(__name__)


class IngestionOrchestrator:
    """
    Orchestrates the document ingestion pipeline.

    Routes sources to appropriate parsers and manages processing.
    Supports PDF, images, audio, video, YouTube, web pages, and office documents.

    Attributes:
        parsers: List of available parser instances.

    Example:
        >>> orchestrator = IngestionOrchestrator()
        >>> result = await orchestrator.process("document.pdf")
        >>> if result.success:
        ...     print(f"Parsed {len(result.contents)} content blocks")
    """

    def __init__(self) -> None:
        """
        Initialize orchestrator with all available parsers.

        Automatically detects and loads optional parsers (audio, video, YouTube,
        office) if their dependencies are available.
        """
        self.parsers: list[BaseParser] = []

        if _pdf_available and PDFParser:
            self.parsers.append(PDFParser())
        if _web_available and WebParser:
            self.parsers.append(WebParser())

        if _image_available and ImageParser:
            self.parsers.append(ImageParser())

        # Add optional parsers if available
        if _audio_available and AudioParser:
            self.parsers.append(AudioParser())
        if _video_available and VideoParser:
            self.parsers.append(VideoParser())
        if _youtube_available and YouTubeParser:
            self.parsers.append(YouTubeParser())
        if _office_available:
            if ExcelParser:
                self.parsers.append(ExcelParser())
            if PowerPointParser:
                self.parsers.append(PowerPointParser())
            if WordParser:
                self.parsers.append(WordParser())
            if TextFileParser:
                self.parsers.append(TextFileParser())

        # Build extension to parser mapping
        self._extension_map: dict[str, BaseParser] = {}
        for parser in self.parsers:
            for ext in parser.supported_extensions:
                self._extension_map[ext] = parser

    def get_parser(self, source: str | Path) -> BaseParser | None:
        """
        Get the appropriate parser for a source.

        Determines the correct parser based on:
        1. URL patterns (for web and YouTube)
        2. File extension
        3. MIME type detection

        Args:
            source: File path or URL to parse.

        Returns:
            Matching parser instance, or None if no parser can handle the source.

        Example:
            >>> parser = orchestrator.get_parser("video.mp4")
            >>> print(parser.__class__.__name__)
            'VideoParser'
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
            if mime_type.startswith("image/") and _image_available and ImageParser:
                return self._extension_map.get(".png") or ImageParser()
            elif mime_type.startswith("audio/") and _audio_available and AudioParser:
                return self._extension_map.get(".mp3") or AudioParser()
            elif mime_type.startswith("video/") and _video_available and VideoParser:
                return self._extension_map.get(".mp4") or VideoParser()
            elif mime_type == "application/pdf" and _pdf_available and PDFParser:
                return self._extension_map.get(".pdf") or PDFParser()
            elif mime_type in [
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "application/vnd.ms-excel",
            ]:
                if _office_available and ExcelParser:
                    return self._extension_map.get(".xlsx") or ExcelParser()
            elif mime_type in [
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "application/vnd.ms-powerpoint",
            ]:
                if _office_available and PowerPointParser:
                    return self._extension_map.get(".pptx") or PowerPointParser()
            elif mime_type in [
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "application/msword",
            ]:
                if _office_available and WordParser:
                    return self._extension_map.get(".docx") or WordParser()
            elif mime_type.startswith("text/"):
                if _office_available and TextFileParser:
                    return self._extension_map.get(".txt") or TextFileParser()

        return None

    async def process(self, source: str | Path, parser_options: dict | None = None) -> ParserResult:
        """
        Process a source through the appropriate parser.

        This is the main entry point for document processing. It automatically
        detects the file type and routes to the correct parser.

        Args:
            source: File path or URL to process.
            parser_options: Optional parser-specific configuration (e.g., OCR settings).

        Returns:
            ParserResult containing:
                - success: Whether parsing succeeded
                - contents: List of ParsedContent blocks
                - metadata: Document metadata
                - error: Error message if failed

        Example:
            >>> result = await orchestrator.process("/path/to/document.pdf")
            >>> if result.success:
            ...     for content in result.contents:
            ...         print(content.content[:100])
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


# Singleton instance removed - use dependency injection
