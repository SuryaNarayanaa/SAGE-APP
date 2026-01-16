"""
SAGE Ingestion Connectors Module.
Parsers for different document types (PDF, images, audio, video, web).
"""

from .base import BaseParser, ParserResult, ParsedContent, ContentType
from .pdf_parser import PDFParser
from .image_parser import ImageParser
from .web_parser import WebParser

# Optional parsers that may have dependency issues on Python 3.14
try:
    from .audio_parser import AudioParser
except ImportError:
    AudioParser = None  # type: ignore

try:
    from .video_parser import VideoParser
except ImportError:
    VideoParser = None  # type: ignore

try:
    from .youtube_parser import YouTubeParser
except ImportError:
    YouTubeParser = None  # type: ignore

try:
    from .office_parser import ExcelParser, PowerPointParser
except ImportError:
    ExcelParser = None  # type: ignore
    PowerPointParser = None  # type: ignore

__all__ = [
    "BaseParser",
    "ParserResult",
    "ParsedContent",
    "ContentType",
    "PDFParser",
    "ImageParser",
    "AudioParser",
    "VideoParser",
    "YouTubeParser",
    "WebParser",
    "ExcelParser",
    "PowerPointParser",
]
