"""
Abstract base class for all content parsers.
Defines the common interface for parsing different file types.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class ContentType(Enum):
    """Enumeration of supported content types."""

    PDF = "pdf"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    WEB = "web"
    YOUTUBE = "youtube"
    TEXT = "text"
    SPREADSHEET = "spreadsheet"
    PRESENTATION = "presentation"


@dataclass
class ParsedContent:
    """Container for parsed content from any source."""

    content: str
    content_type: ContentType
    source_path: str
    metadata: dict = field(default_factory=dict)

    # Optional location information
    page_number: Optional[int] = None
    timestamp_start: Optional[float] = None
    timestamp_end: Optional[float] = None
    bounding_box: Optional[dict] = None

    # For images/tables extracted from documents
    extracted_images: list = field(default_factory=list)
    extracted_tables: list = field(default_factory=list)


@dataclass
class ParserResult:
    """Result from parsing a complete document."""

    success: bool
    contents: list[ParsedContent] = field(default_factory=list)
    error: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    @property
    def full_text(self) -> str:
        """Get concatenated text from all parsed contents."""
        return "\n\n".join(c.content for c in self.contents)

    @property
    def total_pages(self) -> int:
        """Get total number of pages/segments."""
        return len(self.contents)


class BaseParser(ABC):
    """Abstract base class for content parsers."""

    supported_extensions: list[str] = []
    content_type: ContentType = ContentType.TEXT

    @abstractmethod
    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse the source and return structured content.

        Args:
            source: File path or URL to parse
            **kwargs: Additional parser-specific arguments

        Returns:
            ParserResult containing parsed content and metadata
        """
        pass

    @abstractmethod
    async def validate(self, source: str | Path) -> bool:
        """
        Validate that the source can be parsed.

        Args:
            source: File path or URL to validate

        Returns:
            True if source is valid and can be parsed
        """
        pass

    def can_handle(self, source: str | Path) -> bool:
        """
        Check if this parser can handle the given source.

        Args:
            source: File path or URL to check

        Returns:
            True if this parser supports the source
        """
        source_str = str(source).lower()
        return any(source_str.endswith(ext) for ext in self.supported_extensions)

    @staticmethod
    def clean_text(text: str) -> str:
        """Clean and normalize extracted text."""
        # Remove excessive whitespace
        lines = text.split("\n")
        lines = [line.strip() for line in lines]
        lines = [line for line in lines if line]
        return "\n".join(lines)


ParseResult = ParserResult
