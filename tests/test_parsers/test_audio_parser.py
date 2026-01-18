import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from src.ingestion.connectors.audio_parser import AudioParser
from src.ingestion.connectors.base import ContentType


@pytest.fixture
def parser():
    return AudioParser()


@pytest.mark.asyncio
async def test_validate_success(parser):
    with patch("pathlib.Path.exists", return_value=True):
        is_valid = await parser.validate("test.mp3")
        assert is_valid is True


@pytest.mark.asyncio
async def test_validate_invalid_extension(parser):
    with patch("pathlib.Path.exists", return_value=True):
        is_valid = await parser.validate("test.txt")
        assert is_valid is False


@pytest.mark.asyncio
async def test_parse_success(parser):
    # Mock whisper model load and transcribe result
    mock_model = MagicMock()
    mock_result = {
        "text": "Full transcription text.",
        "segments": [
            {"id": 0, "start": 0.0, "end": 2.0, "text": "Segment 1"},
            {"id": 1, "start": 2.0, "end": 4.0, "text": "Segment 2"},
        ],
        "language": "en",
    }
    # transcribe is called in a thread, so return value is direct
    mock_model.transcribe.return_value = mock_result

    # Patch whisper.load_model
    # Note: since we mocked whisper in conftest, src.ingestion.connectors.audio_parser.whisper is the mock

    with (
        patch("src.ingestion.connectors.audio_parser.whisper") as mock_whisper_module,
        patch("src.ingestion.connectors.audio_parser.AudioSegment") as mock_audio_cls,
        patch("pathlib.Path.exists", return_value=True),
    ):
        mock_whisper_module.load_model.return_value = mock_model

        # Mock pydub AudioSegment length (milliseconds)
        mock_audio_instance = MagicMock()
        mock_audio_instance.__len__.return_value = 4000
        mock_audio_cls.from_file.return_value = mock_audio_instance

        result = await parser.parse("test.mp3")

        assert result.success is True
        assert len(result.contents) == 2
        assert result.contents[0].content == "Segment 1"
        assert result.contents[0].timestamp_start == 0.0
        assert result.contents[0].timestamp_end == 2.0
        assert result.metadata["language"] == "en"
        assert result.metadata["duration"] == 4.0
