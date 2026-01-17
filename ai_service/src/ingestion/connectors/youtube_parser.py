"""
YouTube parser using yt-dlp for downloading and Whisper for transcription.
Supports video and audio extraction from YouTube URLs.
"""

import asyncio
import logging
import os
import re
import tempfile
from pathlib import Path
from typing import Optional

import yt_dlp

from .audio_parser import AudioParser
from .base import BaseParser, ContentType, ParsedContent, ParserResult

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
        prefer_captions: bool = True,  # Try YouTube captions first (faster)
    ):
        """
        Initialize YouTube parser.

        Args:
            whisper_model: Whisper model size for transcription
            language: Force transcription language
            download_audio_only: Only download audio track
            prefer_captions: Try to use YouTube's captions before Whisper
        """
        self.whisper_model = whisper_model
        self.language = language
        self.download_audio_only = download_audio_only
        self.prefer_captions = prefer_captions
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
                return ParserResult(success=False, error=f"Invalid YouTube URL: {source}")

            # Create temp directory for download
            with tempfile.TemporaryDirectory() as temp_dir:
                # Get video metadata first
                video_info = await self._get_video_info(url)

                # Try to get existing captions first (much faster than Whisper)
                contents = []
                transcription_source = "whisper"

                if self.prefer_captions:
                    caption_result = await self._extract_captions(url, video_info)
                    if caption_result:
                        contents = caption_result
                        transcription_source = "youtube_captions"
                        logger.info(f"Using YouTube captions for {url}")

                # Fall back to Whisper if no captions
                if not contents:
                    # Download audio
                    audio_path = await self._download_audio(url, temp_dir)

                    if not audio_path:
                        return ParserResult(
                            success=False, error="Failed to download audio from YouTube"
                        )

                    # Transcribe audio
                    audio_result = await self.audio_parser.parse(audio_path)

                    if not audio_result.success:
                        return ParserResult(
                            success=False,
                            error=f"Transcription failed: {audio_result.error}",
                        )

                    # Convert to YouTube-specific content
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
                    "transcription_source": transcription_source,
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

    async def _extract_captions(self, url: str, video_info: dict) -> Optional[list[ParsedContent]]:
        """
        Extract captions/subtitles from YouTube video if available.

        This is much faster than Whisper transcription.

        Args:
            url: YouTube URL
            video_info: Video metadata from yt-dlp

        Returns:
            List of ParsedContent with captions, or None if unavailable
        """
        try:
            # Check if subtitles are available
            subtitles = video_info.get("subtitles", {})
            automatic_captions = video_info.get("automatic_captions", {})

            # Prefer manual subtitles over auto-generated
            caption_tracks = subtitles or automatic_captions

            if not caption_tracks:
                logger.debug(f"No captions available for {url}")
                return None

            # Determine which language to use
            preferred_langs = [self.language] if self.language else ["en", "en-US", "en-GB"]

            selected_lang = None
            selected_track = None

            for lang in preferred_langs:
                if lang in caption_tracks:
                    selected_lang = lang
                    selected_track = caption_tracks[lang]
                    break

            # Fall back to first available language
            if not selected_track and caption_tracks:
                selected_lang = next(iter(caption_tracks))
                selected_track = caption_tracks[selected_lang]

            if not selected_track:
                return None

            # Download captions using yt-dlp
            with tempfile.TemporaryDirectory() as temp_dir:
                caption_file = await self._download_captions(
                    url, temp_dir, selected_lang, is_auto=bool(automatic_captions and not subtitles)
                )

                if not caption_file:
                    return None

                # Parse the caption file (VTT or SRT format)
                captions = self._parse_caption_file(caption_file)

                if not captions:
                    return None

                # Convert to ParsedContent
                contents = []
                for caption in captions:
                    content = ParsedContent(
                        content=caption["text"],
                        content_type=ContentType.YOUTUBE,
                        source_path=url,
                        timestamp_start=caption.get("start"),
                        timestamp_end=caption.get("end"),
                        metadata={
                            "video_id": video_info.get("id"),
                            "title": video_info.get("title"),
                            "caption_language": selected_lang,
                            "caption_type": "auto"
                            if automatic_captions and not subtitles
                            else "manual",
                        },
                    )
                    contents.append(content)

                return contents if contents else None

        except Exception as e:
            logger.warning(f"Caption extraction failed: {e}")
            return None

    async def _download_captions(
        self, url: str, output_dir: str, lang: str, is_auto: bool = False
    ) -> Optional[str]:
        """Download caption file from YouTube."""
        try:
            output_template = os.path.join(output_dir, "captions")

            ydl_opts = {
                "skip_download": True,
                "writesubtitles": not is_auto,
                "writeautomaticsub": is_auto,
                "subtitleslangs": [lang],
                "subtitlesformat": "vtt",
                "outtmpl": output_template,
                "quiet": True,
                "no_warnings": True,
            }

            def download():
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])

            await asyncio.to_thread(download)

            # Find the caption file
            for file in os.listdir(output_dir):
                if file.endswith(".vtt") or file.endswith(".srt"):
                    return os.path.join(output_dir, file)

            return None

        except Exception as e:
            logger.error(f"Caption download failed: {e}")
            return None

    def _parse_caption_file(self, filepath: str) -> list[dict]:
        """Parse VTT or SRT caption file into segments."""
        captions = []

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()

            # Detect format and parse
            if filepath.endswith(".vtt"):
                captions = self._parse_vtt(content)
            else:
                captions = self._parse_srt(content)

        except Exception as e:
            logger.error(f"Failed to parse caption file: {e}")

        return captions

    def _parse_vtt(self, content: str) -> list[dict]:
        """Parse WebVTT format."""
        captions = []
        lines = content.split("\n")

        i = 0
        while i < len(lines):
            line = lines[i].strip()

            # Look for timestamp lines (00:00:00.000 --> 00:00:00.000)
            if "-->" in line:
                parts = line.split("-->")
                if len(parts) == 2:
                    start = self._parse_timestamp(parts[0].strip())
                    end = self._parse_timestamp(parts[1].strip().split()[0])

                    # Collect text lines until empty line
                    text_lines = []
                    i += 1
                    while i < len(lines) and lines[i].strip():
                        # Remove VTT formatting tags
                        text = re.sub(r"<[^>]+>", "", lines[i].strip())
                        if text:
                            text_lines.append(text)
                        i += 1

                    if text_lines:
                        captions.append(
                            {
                                "start": start,
                                "end": end,
                                "text": " ".join(text_lines),
                            }
                        )
            i += 1

        # Merge short captions into longer segments (similar to Whisper output)
        return self._merge_captions(captions, target_duration=30.0)

    def _parse_srt(self, content: str) -> list[dict]:
        """Parse SRT format."""
        captions = []
        blocks = re.split(r"\n\n+", content.strip())

        for block in blocks:
            lines = block.strip().split("\n")
            if len(lines) >= 3:
                # Line 0: sequence number
                # Line 1: timestamps
                # Line 2+: text
                timestamp_line = lines[1]
                if "-->" in timestamp_line:
                    parts = timestamp_line.split("-->")
                    start = self._parse_timestamp(parts[0].strip())
                    end = self._parse_timestamp(parts[1].strip())
                    text = " ".join(lines[2:])

                    captions.append(
                        {
                            "start": start,
                            "end": end,
                            "text": text.strip(),
                        }
                    )

        return self._merge_captions(captions, target_duration=30.0)

    def _parse_timestamp(self, ts: str) -> float:
        """Parse timestamp string to seconds."""
        # Handle both HH:MM:SS.mmm and MM:SS.mmm formats
        ts = ts.replace(",", ".")  # SRT uses comma
        parts = ts.split(":")

        try:
            if len(parts) == 3:
                hours, minutes, seconds = parts
                return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
            elif len(parts) == 2:
                minutes, seconds = parts
                return int(minutes) * 60 + float(seconds)
            else:
                return float(ts)
        except ValueError:
            return 0.0

    def _merge_captions(self, captions: list[dict], target_duration: float = 30.0) -> list[dict]:
        """Merge short caption segments into longer chunks."""
        if not captions:
            return []

        merged = []
        current_text = []
        current_start = captions[0].get("start", 0)
        current_end = captions[0].get("end", 0)

        for caption in captions:
            cap_start = caption.get("start", 0)
            cap_end = caption.get("end", 0)

            # Check if we should start a new segment
            if current_end - current_start >= target_duration and current_text:
                merged.append(
                    {
                        "start": current_start,
                        "end": current_end,
                        "text": " ".join(current_text),
                    }
                )
                current_text = [caption["text"]]
                current_start = cap_start
                current_end = cap_end
            else:
                current_text.append(caption["text"])
                current_end = cap_end

        # Don't forget the last segment
        if current_text:
            merged.append(
                {
                    "start": current_start,
                    "end": current_end,
                    "text": " ".join(current_text),
                }
            )

        return merged
