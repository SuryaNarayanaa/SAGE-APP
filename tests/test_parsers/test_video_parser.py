"""
Tests for VideoParser - video file parsing and transcription.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from src.ingestion.connectors.video_parser import VideoParser
from src.ingestion.connectors.base import ContentType, ParsedContent, ParserResult


@pytest.fixture
def parser():
    return VideoParser()


@pytest.fixture
def parser_with_frames():
    return VideoParser(extract_frames=True, frame_interval=30)


@pytest.mark.asyncio
async def test_validate_success(parser):
    """Test validation of valid video file."""
    with patch("pathlib.Path.exists", return_value=True):
        mock_clip = MagicMock()
        mock_clip.duration = 120.0

        with patch(
            "src.ingestion.connectors.video_parser.VideoFileClip",
            return_value=mock_clip,
        ):
            is_valid = await parser.validate("test.mp4")
            assert is_valid is True
            mock_clip.close.assert_called_once()


@pytest.mark.asyncio
async def test_validate_file_not_exists(parser):
    """Test validation when file does not exist."""
    with patch("pathlib.Path.exists", return_value=False):
        is_valid = await parser.validate("nonexistent.mp4")
        assert is_valid is False


@pytest.mark.asyncio
async def test_validate_invalid_video(parser):
    """Test validation of corrupted or invalid video file."""
    with patch("pathlib.Path.exists", return_value=True):
        with patch(
            "src.ingestion.connectors.video_parser.VideoFileClip",
            side_effect=Exception("Invalid video"),
        ):
            is_valid = await parser.validate("corrupt.mp4")
            assert is_valid is False


@pytest.mark.asyncio
async def test_validate_zero_duration(parser):
    """Test validation of video with zero duration."""
    with patch("pathlib.Path.exists", return_value=True):
        mock_clip = MagicMock()
        mock_clip.duration = 0  # Zero duration

        with patch(
            "src.ingestion.connectors.video_parser.VideoFileClip",
            return_value=mock_clip,
        ):
            is_valid = await parser.validate("empty.mp4")
            assert is_valid is False
            mock_clip.close.assert_called_once()


@pytest.mark.asyncio
async def test_parse_success(parser):
    """Test successful video parsing with audio transcription."""
    mock_audio_content = ParsedContent(
        content="Transcribed audio segment.",
        content_type=ContentType.AUDIO,
        source_path="/tmp/audio.wav",
        timestamp_start=0.0,
        timestamp_end=5.0,
        metadata={"segment_id": 0},
    )
    mock_audio_result = ParserResult(
        success=True,
        contents=[mock_audio_content],
        metadata={"language": "en"},
    )

    with (
        patch("pathlib.Path.exists", return_value=True),
        patch(
            "src.ingestion.connectors.video_parser.VideoFileClip"
        ) as mock_video_clip_cls,
        patch.object(
            parser.audio_parser, "parse", new_callable=AsyncMock
        ) as mock_audio_parse,
        patch("tempfile.NamedTemporaryFile") as mock_temp_file,
        patch("os.path.exists", return_value=True),
        patch("os.unlink"),
    ):
        # Setup video clip mock
        mock_clip = MagicMock()
        mock_clip.duration = 120.0
        mock_clip.fps = 30
        mock_clip.size = (1920, 1080)
        mock_clip.audio = MagicMock()  # Has audio
        mock_clip.audio.write_audiofile = MagicMock()
        mock_video_clip_cls.return_value = mock_clip

        # Setup temp file mock
        mock_temp = MagicMock()
        mock_temp.__enter__ = MagicMock(return_value=mock_temp)
        mock_temp.__exit__ = MagicMock(return_value=False)
        mock_temp.name = "/tmp/audio.wav"
        mock_temp_file.return_value = mock_temp

        # Setup audio parser mock
        mock_audio_parse.return_value = mock_audio_result

        result = await parser.parse("test.mp4")

        assert result.success is True
        assert len(result.contents) == 1
        assert result.contents[0].content_type == ContentType.VIDEO
        assert result.contents[0].content == "Transcribed audio segment."
        assert result.contents[0].timestamp_start == 0.0
        assert result.contents[0].timestamp_end == 5.0
        assert result.metadata["duration"] == 120.0
        assert result.metadata["fps"] == 30
        assert result.metadata["language"] == "en"


@pytest.mark.asyncio
async def test_parse_video_without_audio(parser):
    """Test parsing video file with no audio track."""
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch(
            "src.ingestion.connectors.video_parser.VideoFileClip"
        ) as mock_video_clip_cls,
    ):
        # Setup video clip mock with no audio
        mock_clip = MagicMock()
        mock_clip.duration = 60.0
        mock_clip.fps = 24
        mock_clip.size = (1280, 720)
        mock_clip.audio = None  # No audio track
        mock_video_clip_cls.return_value = mock_clip

        result = await parser.parse("silent_video.mp4")

        assert result.success is True
        assert len(result.contents) == 1
        assert "no audio track" in result.contents[0].content.lower()
        assert result.metadata["has_audio"] is False


@pytest.mark.asyncio
async def test_parse_audio_transcription_fails(parser):
    """Test handling of audio transcription failure."""
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch(
            "src.ingestion.connectors.video_parser.VideoFileClip"
        ) as mock_video_clip_cls,
        patch.object(
            parser.audio_parser, "parse", new_callable=AsyncMock
        ) as mock_audio_parse,
        patch("tempfile.NamedTemporaryFile") as mock_temp_file,
        patch("os.path.exists", return_value=True),
        patch("os.unlink"),
    ):
        # Setup video clip mock
        mock_clip = MagicMock()
        mock_clip.duration = 120.0
        mock_clip.fps = 30
        mock_clip.size = (1920, 1080)
        mock_clip.audio = MagicMock()
        mock_clip.audio.write_audiofile = MagicMock()
        mock_video_clip_cls.return_value = mock_clip

        # Setup temp file mock
        mock_temp = MagicMock()
        mock_temp.__enter__ = MagicMock(return_value=mock_temp)
        mock_temp.__exit__ = MagicMock(return_value=False)
        mock_temp.name = "/tmp/audio.wav"
        mock_temp_file.return_value = mock_temp

        # Audio transcription fails
        mock_audio_parse.return_value = ParserResult(
            success=False, error="Whisper transcription failed"
        )

        result = await parser.parse("test.mp4")

        assert result.success is False
        assert "transcription failed" in result.error.lower()


@pytest.mark.asyncio
async def test_parse_invalid_video_file(parser):
    """Test parsing invalid video file."""
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch(
            "src.ingestion.connectors.video_parser.VideoFileClip",
            side_effect=Exception("Cannot open video"),
        ),
    ):
        result = await parser.parse("invalid.mp4")

        assert result.success is False
        assert "invalid video file" in result.error.lower()


@pytest.mark.asyncio
async def test_parse_with_frame_extraction(parser_with_frames):
    """Test video parsing with frame extraction enabled."""
    mock_audio_content = ParsedContent(
        content="Test content",
        content_type=ContentType.AUDIO,
        source_path="/tmp/audio.wav",
        timestamp_start=0.0,
        timestamp_end=10.0,
        metadata={},
    )
    mock_audio_result = ParserResult(
        success=True,
        contents=[mock_audio_content],
        metadata={"language": "en"},
    )

    with (
        patch("pathlib.Path.exists", return_value=True),
        patch(
            "src.ingestion.connectors.video_parser.VideoFileClip"
        ) as mock_video_clip_cls,
        patch.object(
            parser_with_frames.audio_parser, "parse", new_callable=AsyncMock
        ) as mock_audio_parse,
        patch("tempfile.NamedTemporaryFile") as mock_temp_file,
        patch("os.path.exists", return_value=True),
        patch("os.unlink"),
    ):
        # Setup video clip mock
        mock_clip = MagicMock()
        mock_clip.duration = 90.0  # 90 seconds = 3 frames at 30s intervals
        mock_clip.fps = 30
        mock_clip.size = (1920, 1080)
        mock_clip.audio = MagicMock()
        mock_clip.audio.write_audiofile = MagicMock()
        # Mock frame extraction
        mock_clip.get_frame.return_value = MagicMock(shape=(1080, 1920, 3))
        mock_video_clip_cls.return_value = mock_clip

        # Setup temp file mock
        mock_temp = MagicMock()
        mock_temp.__enter__ = MagicMock(return_value=mock_temp)
        mock_temp.__exit__ = MagicMock(return_value=False)
        mock_temp.name = "/tmp/audio.wav"
        mock_temp_file.return_value = mock_temp

        # Setup audio parser mock
        mock_audio_parse.return_value = mock_audio_result

        result = await parser_with_frames.parse("test.mp4")

        assert result.success is True
        assert "extracted_frames" in result.metadata
        # Should extract frames at 0, 30, 60 seconds (3 frames)
        assert result.metadata["extracted_frames"] == 3


def test_supported_extensions():
    """Test that VideoParser supports expected video formats."""
    parser = VideoParser()
    expected_extensions = [".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv"]

    for ext in expected_extensions:
        assert ext in parser.supported_extensions


def test_content_type():
    """Test that VideoParser has correct content type."""
    parser = VideoParser()
    assert parser.content_type == ContentType.VIDEO


def test_can_handle_video_files():
    """Test can_handle method for video files."""
    parser = VideoParser()

    assert parser.can_handle("video.mp4") is True
    assert parser.can_handle("movie.avi") is True
    assert parser.can_handle("clip.mov") is True
    assert parser.can_handle("/path/to/video.mkv") is True
    assert parser.can_handle("document.pdf") is False
    assert parser.can_handle("audio.mp3") is False


def test_initialization_with_custom_params():
    """Test VideoParser initialization with custom parameters."""
    parser = VideoParser(
        whisper_model="large",
        extract_frames=True,
        frame_interval=30,
        language="es",
    )

    assert parser.whisper_model == "large"
    assert parser.extract_frames is True
    assert parser.frame_interval == 30
    assert parser.language == "es"
