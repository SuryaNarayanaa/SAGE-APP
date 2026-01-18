"""
Tests for YouTubeParser - YouTube video parsing and transcription.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from src.ingestion.connectors.youtube_parser import YouTubeParser
from src.ingestion.connectors.base import ContentType, ParsedContent, ParserResult


@pytest.fixture
def parser():
    return YouTubeParser()


@pytest.fixture
def parser_no_captions():
    return YouTubeParser(prefer_captions=False)


@pytest.fixture
def parser_spanish():
    return YouTubeParser(language="es")


class TestCanHandle:
    """Tests for URL pattern matching."""

    def test_standard_youtube_url(self, parser):
        """Test standard YouTube watch URL."""
        assert parser.can_handle("https://www.youtube.com/watch?v=dQw4w9WgXcQ") is True

    def test_youtube_short_url(self, parser):
        """Test shortened youtu.be URL."""
        assert parser.can_handle("https://youtu.be/dQw4w9WgXcQ") is True

    def test_youtube_embed_url(self, parser):
        """Test embedded YouTube URL."""
        assert parser.can_handle("https://www.youtube.com/embed/dQw4w9WgXcQ") is True

    def test_youtube_without_https(self, parser):
        """Test YouTube URL without https."""
        assert parser.can_handle("www.youtube.com/watch?v=dQw4w9WgXcQ") is True

    def test_non_youtube_url(self, parser):
        """Test non-YouTube URL."""
        assert parser.can_handle("https://vimeo.com/123456") is False

    def test_file_path(self, parser):
        """Test file path (not a URL)."""
        assert parser.can_handle("/path/to/video.mp4") is False


class TestValidate:
    """Tests for YouTube URL validation."""

    @pytest.mark.asyncio
    async def test_validate_success(self, parser):
        """Test validation of valid YouTube URL."""
        with patch("src.ingestion.connectors.youtube_parser.yt_dlp") as mock_ytdlp:
            mock_ydl = MagicMock()
            mock_ydl.extract_info.return_value = {"id": "dQw4w9WgXcQ", "title": "Test"}
            mock_ytdlp.YoutubeDL.return_value.__enter__ = MagicMock(
                return_value=mock_ydl
            )
            mock_ytdlp.YoutubeDL.return_value.__exit__ = MagicMock(return_value=False)

            is_valid = await parser.validate(
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
            )
            assert is_valid is True

    @pytest.mark.asyncio
    async def test_validate_invalid_url(self, parser):
        """Test validation with non-YouTube URL."""
        is_valid = await parser.validate("https://example.com/video")
        assert is_valid is False

    @pytest.mark.asyncio
    async def test_validate_unavailable_video(self, parser):
        """Test validation when video is unavailable."""
        with patch("src.ingestion.connectors.youtube_parser.yt_dlp") as mock_ytdlp:
            mock_ytdlp.YoutubeDL.return_value.__enter__ = MagicMock(
                side_effect=Exception("Video unavailable")
            )

            is_valid = await parser.validate(
                "https://www.youtube.com/watch?v=invalid123"
            )
            assert is_valid is False


class TestParse:
    """Tests for YouTube parsing functionality."""

    @pytest.mark.asyncio
    async def test_parse_with_captions_success(self, parser):
        """Test parsing YouTube video with available captions."""
        video_info = {
            "id": "dQw4w9WgXcQ",
            "title": "Test Video",
            "uploader": "Test Channel",
            "channel_id": "UC123456",
            "duration": 300,
            "upload_date": "20240115",
            "view_count": 1000000,
            "description": "A test video description",
            "subtitles": {"en": [{"url": "http://example.com/subs.vtt"}]},
            "automatic_captions": {},
        }

        mock_captions = [
            ParsedContent(
                content="Hello world",
                content_type=ContentType.YOUTUBE,
                source_path="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                timestamp_start=0.0,
                timestamp_end=5.0,
                metadata={},
            )
        ]

        with (
            patch.object(parser, "validate", new_callable=AsyncMock) as mock_validate,
            patch.object(
                parser, "_get_video_info", new_callable=AsyncMock
            ) as mock_get_info,
            patch.object(
                parser, "_extract_captions", new_callable=AsyncMock
            ) as mock_extract_captions,
        ):
            mock_validate.return_value = True
            mock_get_info.return_value = video_info
            mock_extract_captions.return_value = mock_captions

            result = await parser.parse("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

            assert result.success is True
            assert len(result.contents) == 1
            assert result.contents[0].content == "Hello world"
            assert result.contents[0].content_type == ContentType.YOUTUBE
            assert result.metadata["video_id"] == "dQw4w9WgXcQ"
            assert result.metadata["title"] == "Test Video"
            assert result.metadata["transcription_source"] == "youtube_captions"

    @pytest.mark.asyncio
    async def test_parse_fallback_to_whisper(self, parser):
        """Test parsing falls back to Whisper when no captions available."""
        video_info = {
            "id": "dQw4w9WgXcQ",
            "title": "Test Video",
            "uploader": "Test Channel",
            "channel_id": "UC123456",
            "duration": 60,
            "upload_date": "20240115",
            "view_count": 1000,
            "description": "Test description",
            "subtitles": {},
            "automatic_captions": {},
        }

        mock_audio_content = ParsedContent(
            content="Transcribed from Whisper",
            content_type=ContentType.AUDIO,
            source_path="/tmp/audio.mp3",
            timestamp_start=0.0,
            timestamp_end=30.0,
            metadata={},
        )
        mock_audio_result = ParserResult(
            success=True,
            contents=[mock_audio_content],
            metadata={"language": "en"},
        )

        with (
            patch.object(parser, "validate", new_callable=AsyncMock) as mock_validate,
            patch.object(
                parser, "_get_video_info", new_callable=AsyncMock
            ) as mock_get_info,
            patch.object(
                parser, "_extract_captions", new_callable=AsyncMock
            ) as mock_extract_captions,
            patch.object(
                parser, "_download_audio", new_callable=AsyncMock
            ) as mock_download,
            patch.object(
                parser.audio_parser, "parse", new_callable=AsyncMock
            ) as mock_audio_parse,
            patch("tempfile.TemporaryDirectory") as mock_temp_dir,
        ):
            mock_validate.return_value = True
            mock_get_info.return_value = video_info
            mock_extract_captions.return_value = None  # No captions
            mock_download.return_value = "/tmp/audio.mp3"
            mock_audio_parse.return_value = mock_audio_result

            # Setup temp directory mock
            mock_temp_dir.return_value.__enter__ = MagicMock(return_value="/tmp")
            mock_temp_dir.return_value.__exit__ = MagicMock(return_value=False)

            result = await parser.parse("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

            assert result.success is True
            assert len(result.contents) == 1
            assert result.contents[0].content == "Transcribed from Whisper"
            assert result.metadata["transcription_source"] == "whisper"

    @pytest.mark.asyncio
    async def test_parse_invalid_url(self, parser):
        """Test parsing invalid YouTube URL."""
        with patch.object(parser, "validate", new_callable=AsyncMock) as mock_validate:
            mock_validate.return_value = False

            result = await parser.parse("https://www.youtube.com/watch?v=invalid")

            assert result.success is False
            assert "invalid youtube url" in result.error.lower()

    @pytest.mark.asyncio
    async def test_parse_audio_download_fails(self, parser):
        """Test handling when audio download fails."""
        video_info = {
            "id": "dQw4w9WgXcQ",
            "title": "Test Video",
            "uploader": "Test Channel",
            "channel_id": "UC123456",
            "duration": 60,
            "upload_date": "20240115",
            "view_count": 1000,
            "description": "Test",
            "subtitles": {},
            "automatic_captions": {},
        }

        with (
            patch.object(parser, "validate", new_callable=AsyncMock) as mock_validate,
            patch.object(
                parser, "_get_video_info", new_callable=AsyncMock
            ) as mock_get_info,
            patch.object(
                parser, "_extract_captions", new_callable=AsyncMock
            ) as mock_extract_captions,
            patch.object(
                parser, "_download_audio", new_callable=AsyncMock
            ) as mock_download,
            patch("tempfile.TemporaryDirectory") as mock_temp_dir,
        ):
            mock_validate.return_value = True
            mock_get_info.return_value = video_info
            mock_extract_captions.return_value = None
            mock_download.return_value = None  # Download failed

            mock_temp_dir.return_value.__enter__ = MagicMock(return_value="/tmp")
            mock_temp_dir.return_value.__exit__ = MagicMock(return_value=False)

            result = await parser.parse("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

            assert result.success is False
            assert "failed to download" in result.error.lower()


class TestCaptionParsing:
    """Tests for caption/subtitle parsing."""

    def test_parse_vtt_format(self, parser):
        """Test parsing VTT caption format."""
        vtt_content = """WEBVTT

00:00:00.000 --> 00:00:05.000
Hello world

00:00:05.000 --> 00:00:10.000
This is a test
"""
        captions = parser._parse_vtt(vtt_content)

        assert len(captions) >= 1
        assert "hello world" in captions[0]["text"].lower()

    def test_parse_srt_format(self, parser):
        """Test parsing SRT caption format."""
        srt_content = """1
00:00:00,000 --> 00:00:05,000
Hello world

2
00:00:05,000 --> 00:00:10,000
This is a test
"""
        captions = parser._parse_srt(srt_content)

        assert len(captions) >= 1
        assert "hello world" in captions[0]["text"].lower()

    def test_parse_timestamp_hms(self, parser):
        """Test timestamp parsing with hours:minutes:seconds."""
        ts = parser._parse_timestamp("01:30:45.500")
        assert ts == 1 * 3600 + 30 * 60 + 45.5

    def test_parse_timestamp_ms(self, parser):
        """Test timestamp parsing with minutes:seconds."""
        ts = parser._parse_timestamp("05:30.000")
        assert ts == 5 * 60 + 30.0

    def test_merge_captions(self, parser):
        """Test merging short caption segments."""
        short_captions = [
            {"start": 0.0, "end": 2.0, "text": "Hello"},
            {"start": 2.0, "end": 4.0, "text": "world"},
            {"start": 4.0, "end": 6.0, "text": "test"},
        ]

        merged = parser._merge_captions(short_captions, target_duration=10.0)

        # Should merge into fewer segments
        assert len(merged) <= len(short_captions)
        # Should preserve all text
        full_text = " ".join(c["text"] for c in merged)
        assert "Hello" in full_text
        assert "world" in full_text
        assert "test" in full_text


class TestConfiguration:
    """Tests for parser configuration."""

    def test_content_type(self, parser):
        """Test that YouTubeParser has correct content type."""
        assert parser.content_type == ContentType.YOUTUBE

    def test_supported_extensions_empty(self, parser):
        """Test that YouTubeParser has no supported extensions (URL-based)."""
        assert parser.supported_extensions == []

    def test_initialization_with_custom_params(self):
        """Test YouTubeParser initialization with custom parameters."""
        parser = YouTubeParser(
            whisper_model="large",
            language="fr",
            download_audio_only=False,
            prefer_captions=False,
        )

        assert parser.whisper_model == "large"
        assert parser.language == "fr"
        assert parser.download_audio_only is False
        assert parser.prefer_captions is False

    def test_default_configuration(self, parser):
        """Test default configuration values."""
        assert parser.whisper_model == "base"
        assert parser.language is None
        assert parser.download_audio_only is True
        assert parser.prefer_captions is True


class TestHelperMethods:
    """Tests for helper methods."""

    @pytest.mark.asyncio
    async def test_get_video_info_success(self, parser):
        """Test successful video info extraction."""
        mock_info = {
            "id": "test123",
            "title": "Test Video",
            "duration": 120,
        }

        with patch("src.ingestion.connectors.youtube_parser.yt_dlp") as mock_ytdlp:
            mock_ydl = MagicMock()
            mock_ydl.extract_info.return_value = mock_info
            mock_ytdlp.YoutubeDL.return_value.__enter__ = MagicMock(
                return_value=mock_ydl
            )
            mock_ytdlp.YoutubeDL.return_value.__exit__ = MagicMock(return_value=False)

            with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_to_thread:
                mock_to_thread.return_value = mock_info

                result = await parser._get_video_info(
                    "https://www.youtube.com/watch?v=test123"
                )

                assert result["id"] == "test123"
                assert result["title"] == "Test Video"

    @pytest.mark.asyncio
    async def test_get_video_info_failure(self, parser):
        """Test video info extraction failure."""
        with patch(
            "asyncio.to_thread",
            new_callable=AsyncMock,
            side_effect=Exception("API error"),
        ):
            result = await parser._get_video_info(
                "https://www.youtube.com/watch?v=test123"
            )

            assert result == {}

    @pytest.mark.asyncio
    async def test_download_audio_success(self, parser):
        """Test successful audio download."""
        with (
            patch("asyncio.to_thread", new_callable=AsyncMock),
            patch("os.listdir", return_value=["audio.mp3"]),
            patch("os.path.join", return_value="/tmp/audio.mp3"),
        ):
            result = await parser._download_audio(
                "https://www.youtube.com/watch?v=test123", "/tmp"
            )

            assert result == "/tmp/audio.mp3"

    @pytest.mark.asyncio
    async def test_download_audio_failure(self, parser):
        """Test audio download failure."""
        with patch(
            "asyncio.to_thread",
            new_callable=AsyncMock,
            side_effect=Exception("Download failed"),
        ):
            result = await parser._download_audio(
                "https://www.youtube.com/watch?v=test123", "/tmp"
            )

            assert result is None
