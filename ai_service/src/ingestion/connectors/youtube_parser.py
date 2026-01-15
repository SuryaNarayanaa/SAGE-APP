"""
YouTube parser using yt-dlp for downloading and Whisper for transcription.
Supports video and audio extraction from YouTube URLs.
"""

import asyncio
from pathlib import Path
from typing import Optional
import logging
import tempfile
import os
import re

import yt_dlp

from .base import BaseParser, ParserResult, ParsedContent, ContentType
from .audio_parser import AudioParser


logger = logging.getLogger(__name__)


class YouTubeParser(BaseParser):
    """Parser for YouTube videos - downloads and transcribes."""

    supported_extensions = []  # URL-based, not file extension
    content_type = ContentType.YOUTUBE

    # YouTube URL patterns
    YOUTUBE_PATTERNS = [
        r"(?:https?://)?(?:www\.)?youtube\.com/watch\?v=[\w-]+",
        r"(?:https?://)?(?:www\.)?youtu\.be/[\w-]+",
        r"(?:https?://)?(?:www\.)?youtube\.com/embed/[\w-]+",
    ]

    def __init__(
        self,
        whisper_model: str = "base",
        language: Optional[str] = None,
        download_audio_only: bool = True,
    ):
        """
        Initialize YouTube parser.

        Args:
            whisper_model: Whisper model size for transcription
            language: Force transcription language
            download_audio_only: Only download audio track
        """
        self.whisper_model = whisper_model
        self.language = language
        self.download_audio_only = download_audio_only
        self.audio_parser = AudioParser(model_size=whisper_model, language=language)

    def can_handle(self, source: str | Path) -> bool:
        """Check if source is a YouTube URL."""
        source_str = str(source)
        return any(re.match(pattern, source_str) for pattern in self.YOUTUBE_PATTERNS)

    async def validate(self, source: str | Path) -> bool:
        """Validate that the URL is a valid YouTube video."""
        try:
            if not self.can_handle(source):
                return False

            # Try to extract info without downloading
            ydl_opts = {"quiet": True, "no_warnings": True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(str(source), download=False)
                return info is not None
        except Exception as e:
            logger.error(f"YouTube validation failed: {e}")
            return False

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse YouTube video - download audio and transcribe.

        Args:
            source: YouTube URL
            **kwargs: Additional options

        Returns:
            ParserResult with timestamped transcription
        """
        try:
            url = str(source)
            if not await self.validate(url):
                return ParserResult(
                    success=False, error=f"Invalid YouTube URL: {source}"
                )

            # Create temp directory for download
            with tempfile.TemporaryDirectory() as temp_dir:
                # Download audio
                audio_path = await self._download_audio(url, temp_dir)

                if not audio_path:
                    return ParserResult(
                        success=False, error="Failed to download audio from YouTube"
                    )

                # Get video metadata
                video_info = await self._get_video_info(url)

                # Transcribe audio
                audio_result = await self.audio_parser.parse(audio_path)

                if not audio_result.success:
                    return ParserResult(
                        success=False,
                        error=f"Transcription failed: {audio_result.error}",
                    )

                # Convert to YouTube-specific content
                contents = []
                for audio_content in audio_result.contents:
                    content = ParsedContent(
                        content=audio_content.content,
                        content_type=ContentType.YOUTUBE,
                        source_path=url,
                        timestamp_start=audio_content.timestamp_start,
                        timestamp_end=audio_content.timestamp_end,
                        metadata={
                            **audio_content.metadata,
                            "video_id": video_info.get("id"),
                            "title": video_info.get("title"),
                        },
                    )
                    contents.append(content)

                metadata = {
                    "video_id": video_info.get("id"),
                    "title": video_info.get("title"),
                    "channel": video_info.get("uploader"),
                    "channel_id": video_info.get("channel_id"),
                    "duration": video_info.get("duration"),
                    "upload_date": video_info.get("upload_date"),
                    "view_count": video_info.get("view_count"),
                    "description": video_info.get("description", "")[:500],
                    "language": audio_result.metadata.get("language"),
                    "segment_count": len(contents),
                }

                return ParserResult(success=True, contents=contents, metadata=metadata)

        except Exception as e:
            logger.exception(f"Error parsing YouTube video: {e}")
            return ParserResult(success=False, error=str(e))

    async def _download_audio(self, url: str, output_dir: str) -> Optional[str]:
        """Download audio from YouTube video."""
        try:
            output_template = os.path.join(output_dir, "audio.%(ext)s")

            ydl_opts = {
                "format": "bestaudio/best",
                "outtmpl": output_template,
                "postprocessors": [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "192",
                    }
                ],
                "quiet": True,
                "no_warnings": True,
            }

            def download():
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])

            await asyncio.to_thread(download)

            # Find the downloaded file
            for file in os.listdir(output_dir):
                if file.startswith("audio"):
                    return os.path.join(output_dir, file)

            return None

        except Exception as e:
            logger.error(f"YouTube download failed: {e}")
            return None

    async def _get_video_info(self, url: str) -> dict:
        """Get video metadata without downloading."""
        try:
            ydl_opts = {"quiet": True, "no_warnings": True}

            def extract_info():
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    return ydl.extract_info(url, download=False)

            return await asyncio.to_thread(extract_info) or {}
        except Exception as e:
            logger.error(f"Failed to get video info: {e}")
            return {}
