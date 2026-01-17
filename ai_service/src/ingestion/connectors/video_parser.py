"""
Video parser that extracts audio and transcribes using Whisper.
Also supports frame extraction for visual content analysis.
"""

import logging
import os
import tempfile
from pathlib import Path
from typing import Optional

from moviepy import VideoFileClip

from .audio_parser import AudioParser
from .base import BaseParser, ContentType, ParsedContent, ParserResult

logger = logging.getLogger(__name__)


class VideoParser(BaseParser):
    """Parser for video files - extracts audio and transcribes."""

    supported_extensions = [".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv"]
    content_type = ContentType.VIDEO

    def __init__(
        self,
        whisper_model: str = "base",
        extract_frames: bool = False,
        frame_interval: int = 60,  # Extract frame every N seconds
        language: Optional[str] = None,
    ):
        """
        Initialize video parser.

        Args:
            whisper_model: Whisper model size for transcription
            extract_frames: Whether to extract key frames
            frame_interval: Interval between frame extractions (seconds)
            language: Force transcription language
        """
        self.whisper_model = whisper_model
        self.extract_frames = extract_frames
        self.frame_interval = frame_interval
        self.language = language
        self.audio_parser = AudioParser(model_size=whisper_model, language=language)

    async def validate(self, source: str | Path) -> bool:
        """Validate that the file is a valid video file."""
        try:
            path = Path(source)
            if not path.exists():
                return False

            # Try to open with moviepy
            clip = VideoFileClip(str(path))
            is_valid = clip.duration > 0
            clip.close()
            return is_valid
        except Exception as e:
            logger.error(f"Video validation failed: {e}")
            return False

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse video file - extract audio and transcribe.

        Args:
            source: Path to video file
            **kwargs: Additional options

        Returns:
            ParserResult with timestamped transcription
        """
        try:
            path = Path(source)
            if not await self.validate(path):
                return ParserResult(success=False, error=f"Invalid video file: {source}")

            # Extract video metadata
            clip = VideoFileClip(str(path))
            video_metadata = {
                "duration": clip.duration,
                "fps": clip.fps,
                "size": clip.size,
                "rotation": getattr(clip, "rotation", 0),
            }

            # Extract audio to temp file
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_audio:
                temp_audio_path = temp_audio.name

            try:
                # Check if video has audio track
                if clip.audio is None:
                    logger.warning(f"Video has no audio track: {path}")
                    clip.close()

                    # Return metadata only for silent videos
                    contents = [
                        ParsedContent(
                            content="[Video has no audio track - visual content only]",
                            content_type=ContentType.VIDEO,
                            source_path=str(path),
                            metadata={"note": "silent_video"},
                        )
                    ]

                    # Still extract frames if enabled
                    extracted_frames = []
                    if self.extract_frames:
                        extracted_frames = await self._extract_frames(
                            path, video_metadata["duration"]
                        )

                    video_metadata["extracted_frames"] = len(extracted_frames)
                    video_metadata["has_audio"] = False

                    return ParserResult(success=True, contents=contents, metadata=video_metadata)

                # Extract audio track
                logger.info(f"Extracting audio from video: {path}")
                clip.audio.write_audiofile(temp_audio_path, verbose=False, logger=None)
                clip.close()

                # Transcribe audio
                audio_result = await self.audio_parser.parse(temp_audio_path)

                if not audio_result.success:
                    return ParserResult(
                        success=False,
                        error=f"Audio transcription failed: {audio_result.error}",
                    )

                # Convert audio contents to video contents
                contents = []
                for audio_content in audio_result.contents:
                    content = ParsedContent(
                        content=audio_content.content,
                        content_type=ContentType.VIDEO,
                        source_path=str(path),
                        timestamp_start=audio_content.timestamp_start,
                        timestamp_end=audio_content.timestamp_end,
                        metadata=audio_content.metadata,
                    )
                    contents.append(content)

                # Extract frames if enabled
                extracted_frames = []
                if self.extract_frames:
                    extracted_frames = await self._extract_frames(path, video_metadata["duration"])

                metadata = {
                    **video_metadata,
                    "language": audio_result.metadata.get("language"),
                    "segment_count": len(contents),
                    "extracted_frames": len(extracted_frames),
                }

                return ParserResult(success=True, contents=contents, metadata=metadata)

            finally:
                # Clean up temp audio file
                if os.path.exists(temp_audio_path):
                    os.unlink(temp_audio_path)

        except Exception as e:
            logger.exception(f"Error parsing video: {e}")
            return ParserResult(success=False, error=str(e))

    async def _extract_frames(self, path: Path, duration: float) -> list[dict]:
        """
        Extract key frames from video at specified intervals.

        Args:
            path: Path to video file
            duration: Video duration in seconds

        Returns:
            List of frame metadata
        """
        frames = []
        try:
            clip = VideoFileClip(str(path))

            for timestamp in range(0, int(duration), self.frame_interval):
                frame = clip.get_frame(timestamp)
                frames.append({"timestamp": timestamp, "size": frame.shape[:2]})

            clip.close()
        except Exception as e:
            logger.warning(f"Frame extraction failed: {e}")

        return frames
