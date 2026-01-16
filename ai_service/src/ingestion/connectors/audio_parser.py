"""
Audio parser using OpenAI Whisper for transcription.
Supports various audio formats including MP3, WAV, FLAC, etc.
"""

import asyncio
from pathlib import Path
from typing import Optional
import logging

try:
    from pydub import AudioSegment
    import whisper

    _audio_deps_available = True
except ImportError:
    AudioSegment = None
    whisper = None
    _audio_deps_available = False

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
            language: Optional language code for transcription
            segment_duration: Duration of each text segment in seconds
        """
        self.model_size = model_size
        self.language = language
        self.segment_duration = segment_duration
        self._model = None

    async def _get_model(self):
        """Lazy load Whisper model."""
        if not _audio_deps_available:
            raise ImportError(
                "Audio dependencies (pydub, whisper, audioop) not available. "
                "Note: audioop is removed in Python 3.14."
            )

        if self._model is None:
            # Load model in a thread to avoid blocking
            self._model = await asyncio.to_thread(whisper.load_model, self.model_size)
        return self._model

    async def validate(self, source: str | Path) -> bool:
        """Validate that the source is a valid audio file."""
        if not _audio_deps_available:
            return False

        file_path = Path(source)
        return file_path.exists() and file_path.suffix.lower() in self.supported_extensions

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse audio file using Whisper transcription.

        Args:
            source: Path to the audio file
            **kwargs: Additional options

        Returns:
            ParserResult with timestamped transcription segments
        """
        if not _audio_deps_available:
            return ParserResult(
                success=False,
                error="Audio dependencies (pydub, whisper, audioop) not available. "
                "Note: audioop is removed in Python 3.14.",
            )

        file_path = Path(source)

        if not await self.validate(file_path):
            return ParserResult(success=False, error=f"Invalid audio file: {source}")

        try:
            # Load the Whisper model
            model = await self._get_model()

            # Transcribe the audio file
            logger.info(f"Transcribing audio file: {file_path}")

            transcribe_options = {
                "verbose": False,
            }
            if self.language:
                transcribe_options["language"] = self.language

            # Run transcription in a thread to avoid blocking
            result = await asyncio.to_thread(model.transcribe, str(file_path), **transcribe_options)

            # Extract segments with timestamps
            segments = result.get("segments", [])
            detected_language = result.get("language", self.language or "unknown")
            full_text = result.get("text", "")

            contents = []

            if segments:
                # Create ParsedContent for each segment
                for segment in segments:
                    segment_text = segment.get("text", "").strip()
                    if not segment_text:
                        continue

                    start_time = segment.get("start", 0)
                    end_time = segment.get("end", 0)

                    content = ParsedContent(
                        content=segment_text,
                        content_type=ContentType.AUDIO,
                        source_path=str(file_path),
                        timestamp_start=start_time,
                        timestamp_end=end_time,
                        metadata={
                            "segment_id": segment.get("id", 0),
                            "timestamp": self.format_timestamp(start_time),
                            "duration": end_time - start_time,
                            "no_speech_prob": segment.get("no_speech_prob", 0),
                        },
                    )
                    contents.append(content)
            else:
                # Fallback: create single content from full text
                if full_text.strip():
                    contents.append(
                        ParsedContent(
                            content=full_text.strip(),
                            content_type=ContentType.AUDIO,
                            source_path=str(file_path),
                            metadata={"format": "full_transcript"},
                        )
                    )

            # Get audio duration using pydub
            try:
                audio = AudioSegment.from_file(str(file_path))
                duration_seconds = len(audio) / 1000.0
            except Exception:
                duration_seconds = segments[-1].get("end", 0) if segments else 0

            metadata = {
                "language": detected_language,
                "duration": duration_seconds,
                "segment_count": len(contents),
                "model": self.model_size,
                "total_text_length": len(full_text),
            }

            logger.info(
                f"Audio transcription complete: {len(contents)} segments, "
                f"language={detected_language}, duration={duration_seconds:.1f}s"
            )

            return ParserResult(
                success=True,
                contents=contents,
                metadata=metadata,
            )

        except Exception as e:
            logger.exception(f"Error parsing audio {source}: {e}")
            return ParserResult(success=False, error=str(e))

    def format_timestamp(self, seconds: float) -> str:
        """Format seconds as HH:MM:SS."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
