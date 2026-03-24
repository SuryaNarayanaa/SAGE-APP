"""
SAGE Ingestion Connectors Module.
Parsers for different document types (PDF, images, audio, video, web).
"""

from .base import BaseParser, ContentType, ParsedContent, ParserResult
try:
    from .web_parser import WebParser
except ImportError:
    WebParser = None  # type: ignore

try:
    from .pdf_parser import PDFParser
except ImportError:
    PDFParser = None  # type: ignore

try:
    from .image_parser import ImageParser
except ImportError:
    ImageParser = None  # type: ignore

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
    from .office_parser import ExcelParser, PowerPointParser, TextFileParser, WordParser
except ImportError:
    ExcelParser = None  # type: ignore
    PowerPointParser = None  # type: ignore
    WordParser = None  # type: ignore
    TextFileParser = None  # type: ignore

__all__ = [
    "BaseParser",
    "ParserResult",
    "ParsedContent",
    "ContentType",
    "AudioParser",
    "VideoParser",
    "YouTubeParser",
    "ExcelParser",
    "PowerPointParser",
    "WordParser",
    "TextFileParser",
]

if ImageParser is not None:
    __all__.append("ImageParser")
if PDFParser is not None:
    __all__.append("PDFParser")
if WebParser is not None:
    __all__.append("WebParser")
