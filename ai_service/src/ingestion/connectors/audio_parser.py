"""
Audio parser using OpenAI Whisper for transcription.
Supports various audio formats including MP3, WAV, FLAC, etc.
"""

import asyncio
from pathlib import Path
from typing import Optional
import logging

from pydub import AudioSegment
import whisper

from .base import BaseParser, ParserResult, ParsedContent, ContentType


logger = logging.getLogger(__name__)


class AudioParser(BaseParser):
    """Parser for audio files using Whisper transcription."""

    supported_extensions = [".mp3", ".wav", ".flac", ".m4a", ".ogg", ".wma", ".aac"]
    content_type = ContentType.AUDIO

    def __init__(
        self,
        model_size: str = "base",
        language: Optional[str] = None,
        segment_duration: int = 30,  # seconds per segment
    ):
        """
        Initialize audio parser.

        Args:
            model_size: Whisper model size (tiny, base, small, medium, large)
            language: Force specific language, None for auto-detection
            segment_duration: Duration of each transcription segment
        """
        self.model_size = model_size
        self.language = language
        self.segment_duration = segment_duration
        self._model = None

    @property
    def model(self):
        """Lazy-load Whisper model."""
        if self._model is None:
            logger.info(f"Loading Whisper model: {self.model_size}")
            self._model = whisper.load_model(self.model_size)
        return self._model

    async def validate(self, source: str | Path) -> bool:
        """Validate that the file is a valid audio file."""
        try:
            path = Path(source)
            if not path.exists():
                return False

            # Try to load with pydub
            AudioSegment.from_file(str(path))
            return True
        except Exception as e:
            logger.error(f"Audio validation failed: {e}")
            return False

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse audio file and transcribe using Whisper.

        Args:
            source: Path to audio file
            **kwargs: Additional options

        Returns:
            ParserResult with timestamped transcription
        """
        try:
            path = Path(source)
            if not await self.validate(path):
                return ParserResult(
                    success=False, error=f"Invalid audio file: {source}"
                )

            # Get audio metadata
            audio = AudioSegment.from_file(str(path))
            duration_seconds = len(audio) / 1000.0

            # Transcribe with Whisper
            result = await asyncio.to_thread(
                self.model.transcribe, str(path), language=self.language, verbose=False
            )

            # Parse segments into ParsedContent
            contents = []
            for segment in result.get("segments", []):
                content = ParsedContent(
                    content=segment["text"].strip(),
                    content_type=ContentType.AUDIO,
                    source_path=str(path),
                    timestamp_start=segment["start"],
                    timestamp_end=segment["end"],
                    metadata={
                        "id": segment["id"],
                        "seek": segment.get("seek"),
                        "tokens": segment.get("tokens"),
                        "temperature": segment.get("temperature"),
                        "avg_logprob": segment.get("avg_logprob"),
                        "compression_ratio": segment.get("compression_ratio"),
                        "no_speech_prob": segment.get("no_speech_prob"),
                    },
                )
                contents.append(content)

            metadata = {
                "duration_seconds": duration_seconds,
                "language": result.get("language"),
                "channels": audio.channels,
                "sample_rate": audio.frame_rate,
                "segment_count": len(contents),
            }

            return ParserResult(success=True, contents=contents, metadata=metadata)

        except Exception as e:
            logger.exception(f"Error parsing audio: {e}")
            return ParserResult(success=False, error=str(e))

    def format_timestamp(self, seconds: float) -> str:
        """Format seconds as HH:MM:SS."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
