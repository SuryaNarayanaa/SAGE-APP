"""
SAGE Ingestion Connectors Module.
Parsers for different document types (PDF, images, audio, video, web).
"""

from .base import BaseParser, ParseResult
from .pdf_parser import PDFParser
from .image_parser import ImageParser
from .audio_parser import AudioParser
from .video_parser import VideoParser
from .youtube_parser import YouTubeParser
from .web_parser import WebParser
from .office_parser import ExcelParser, PowerPointParser

__all__ = [
    "BaseParser",
    "ParseResult",
    "PDFParser",
    "ImageParser",
    "AudioParser",
    "VideoParser",
    "YouTubeParser",
    "WebParser",
    "ExcelParser",
    "PowerPointParser",
]
