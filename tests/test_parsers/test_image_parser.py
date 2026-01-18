"""
Tests for ImageParser - image file parsing with OCR.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from src.ingestion.connectors.image_parser import ImageParser
from src.ingestion.connectors.base import ContentType


@pytest.fixture
def parser():
    return ImageParser()


@pytest.fixture
def parser_no_preprocess():
    return ImageParser(preprocess=False)


@pytest.fixture
def parser_spanish():
    return ImageParser(language="spa")


@pytest.mark.asyncio
async def test_validate_success(parser):
    """Test validation of valid image file."""
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("src.ingestion.connectors.image_parser.Image") as mock_image_module,
    ):
        mock_img = MagicMock()
        mock_img.verify = MagicMock()
        mock_img.__enter__ = MagicMock(return_value=mock_img)
        mock_img.__exit__ = MagicMock(return_value=False)
        mock_image_module.open.return_value = mock_img

        is_valid = await parser.validate("test.png")
        assert is_valid is True


@pytest.mark.asyncio
async def test_validate_file_not_exists(parser):
    """Test validation when file does not exist."""
    with patch("pathlib.Path.exists", return_value=False):
        is_valid = await parser.validate("nonexistent.png")
        assert is_valid is False


@pytest.mark.asyncio
async def test_validate_invalid_image(parser):
    """Test validation of corrupted image file."""
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch(
            "src.ingestion.connectors.image_parser.Image.open",
            side_effect=Exception("Invalid image"),
        ),
    ):
        is_valid = await parser.validate("corrupt.png")
        assert is_valid is False


@pytest.mark.asyncio
async def test_parse_success_with_preprocessing(parser):
    """Test successful image parsing with OCR and preprocessing."""
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("src.ingestion.connectors.image_parser.Image") as mock_image_module,
        patch("src.ingestion.connectors.image_parser.pytesseract") as mock_tesseract,
        patch("asyncio.to_thread", new_callable=AsyncMock) as mock_to_thread,
    ):
        # Setup validation mock
        mock_img_validate = MagicMock()
        mock_img_validate.verify = MagicMock()
        mock_img_validate.__enter__ = MagicMock(return_value=mock_img_validate)
        mock_img_validate.__exit__ = MagicMock(return_value=False)

        # Setup main image mock
        mock_img = MagicMock()
        mock_img.width = 800
        mock_img.height = 600
        mock_img.format = "PNG"
        mock_img.mode = "RGB"
        mock_img.info = {"dpi": (300, 300)}

        # Make open return different things for context manager vs normal call
        mock_image_module.open.side_effect = [mock_img_validate, mock_img]

        # Mock preprocessing - need to mock _preprocess_image
        with patch.object(
            parser, "_preprocess_image", new_callable=AsyncMock
        ) as mock_preprocess:
            mock_preprocess.return_value = mock_img

            # Mock OCR result
            mock_to_thread.return_value = "This is extracted text from image."

            result = await parser.parse("test.png")

            assert result.success is True
            assert len(result.contents) == 1
            assert "extracted text" in result.contents[0].content.lower()
            assert result.contents[0].content_type == ContentType.IMAGE
            assert result.metadata["width"] == 800
            assert result.metadata["height"] == 600
            assert result.metadata["format"] == "PNG"


@pytest.mark.asyncio
async def test_parse_success_without_preprocessing(parser_no_preprocess):
    """Test image parsing without preprocessing."""
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("src.ingestion.connectors.image_parser.Image") as mock_image_module,
        patch("asyncio.to_thread", new_callable=AsyncMock) as mock_to_thread,
    ):
        # Setup validation mock
        mock_img_validate = MagicMock()
        mock_img_validate.verify = MagicMock()
        mock_img_validate.__enter__ = MagicMock(return_value=mock_img_validate)
        mock_img_validate.__exit__ = MagicMock(return_value=False)

        # Setup main image mock
        mock_img = MagicMock()
        mock_img.width = 1024
        mock_img.height = 768
        mock_img.format = "JPEG"
        mock_img.mode = "RGB"
        mock_img.info = {}

        mock_image_module.open.side_effect = [mock_img_validate, mock_img]

        # Mock OCR result
        mock_to_thread.return_value = "OCR text result"

        result = await parser_no_preprocess.parse("photo.jpg")

        assert result.success is True
        assert result.contents[0].content == "OCR text result"


@pytest.mark.asyncio
async def test_parse_empty_ocr_result(parser):
    """Test handling of image with no extractable text."""
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("src.ingestion.connectors.image_parser.Image") as mock_image_module,
        patch("asyncio.to_thread", new_callable=AsyncMock) as mock_to_thread,
    ):
        # Setup mocks
        mock_img_validate = MagicMock()
        mock_img_validate.verify = MagicMock()
        mock_img_validate.__enter__ = MagicMock(return_value=mock_img_validate)
        mock_img_validate.__exit__ = MagicMock(return_value=False)

        mock_img = MagicMock()
        mock_img.width = 400
        mock_img.height = 300
        mock_img.format = "PNG"
        mock_img.mode = "RGB"
        mock_img.info = {}

        mock_image_module.open.side_effect = [mock_img_validate, mock_img]

        with patch.object(
            parser, "_preprocess_image", new_callable=AsyncMock
        ) as mock_preprocess:
            mock_preprocess.return_value = mock_img

            # Empty OCR result
            mock_to_thread.return_value = "   \n\n   "

            result = await parser.parse("blank.png")

            assert result.success is True
            # Clean text should handle empty/whitespace content
            assert result.contents[0].content == ""


@pytest.mark.asyncio
async def test_parse_invalid_image_file(parser):
    """Test parsing invalid image file."""
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch(
            "src.ingestion.connectors.image_parser.Image.open",
            side_effect=Exception("Cannot open image"),
        ),
    ):
        result = await parser.parse("invalid.png")

        assert result.success is False
        assert "invalid image file" in result.error.lower()


@pytest.mark.asyncio
async def test_parse_ocr_failure(parser):
    """Test handling of OCR failure."""
    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("src.ingestion.connectors.image_parser.Image") as mock_image_module,
        patch(
            "asyncio.to_thread",
            new_callable=AsyncMock,
            side_effect=Exception("Tesseract not found"),
        ),
    ):
        # Setup mocks
        mock_img_validate = MagicMock()
        mock_img_validate.verify = MagicMock()
        mock_img_validate.__enter__ = MagicMock(return_value=mock_img_validate)
        mock_img_validate.__exit__ = MagicMock(return_value=False)

        mock_img = MagicMock()
        mock_img.width = 800
        mock_img.height = 600
        mock_img.format = "PNG"
        mock_img.mode = "RGB"
        mock_img.info = {}

        mock_image_module.open.side_effect = [mock_img_validate, mock_img]

        with patch.object(
            parser, "_preprocess_image", new_callable=AsyncMock
        ) as mock_preprocess:
            mock_preprocess.return_value = mock_img

            result = await parser.parse("test.png")

            assert result.success is False
            assert "tesseract" in result.error.lower()


def test_supported_extensions():
    """Test that ImageParser supports expected image formats."""
    parser = ImageParser()
    expected_extensions = [
        ".png",
        ".jpg",
        ".jpeg",
        ".tiff",
        ".tif",
        ".bmp",
        ".gif",
        ".webp",
    ]

    for ext in expected_extensions:
        assert ext in parser.supported_extensions


def test_content_type():
    """Test that ImageParser has correct content type."""
    parser = ImageParser()
    assert parser.content_type == ContentType.IMAGE


def test_can_handle_image_files():
    """Test can_handle method for image files."""
    parser = ImageParser()

    assert parser.can_handle("image.png") is True
    assert parser.can_handle("photo.jpg") is True
    assert parser.can_handle("scan.tiff") is True
    assert parser.can_handle("/path/to/picture.jpeg") is True
    assert parser.can_handle("animation.gif") is True
    assert parser.can_handle("modern.webp") is True
    assert parser.can_handle("document.pdf") is False
    assert parser.can_handle("video.mp4") is False


def test_initialization_with_custom_params():
    """Test ImageParser initialization with custom parameters."""
    parser = ImageParser(language="deu", preprocess=False, dpi=150)

    assert parser.language == "deu"
    assert parser.preprocess is False
    assert parser.dpi == 150


def test_clean_text_method():
    """Test the clean_text static method."""
    parser = ImageParser()

    # Test with excessive whitespace
    input_text = "  Line 1  \n\n\n  Line 2  \n   \n Line 3  "
    result = parser.clean_text(input_text)

    # Should remove empty lines and trim whitespace
    assert "Line 1" in result
    assert "Line 2" in result
    assert "Line 3" in result
    # Should not have multiple consecutive empty lines
    assert "\n\n\n" not in result
