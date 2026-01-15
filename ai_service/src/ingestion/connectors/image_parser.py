"""
Image parser using Tesseract OCR for text extraction.
Supports various image formats including PNG, JPG, TIFF, etc.
"""

import asyncio
from pathlib import Path
from typing import Optional
import logging

from PIL import Image
import pytesseract

from .base import BaseParser, ParserResult, ParsedContent, ContentType


logger = logging.getLogger(__name__)


class ImageParser(BaseParser):
    """Parser for image files using OCR."""

    supported_extensions = [
        ".png",
        ".jpg",
        ".jpeg",
        ".tiff",
        ".tif",
        ".bmp",
        ".gif",
        ".webp",
    ]
    content_type = ContentType.IMAGE

    def __init__(self, language: str = "eng", preprocess: bool = True, dpi: int = 300):
        """
        Initialize image parser.

        Args:
            language: Tesseract language code
            preprocess: Whether to preprocess images for better OCR
            dpi: DPI for image processing
        """
        self.language = language
        self.preprocess = preprocess
        self.dpi = dpi

    async def validate(self, source: str | Path) -> bool:
        """Validate that the file is a valid image."""
        try:
            path = Path(source)
            if not path.exists():
                return False

            # Try to open with PIL
            with Image.open(path) as img:
                img.verify()
            return True
        except Exception as e:
            logger.error(f"Image validation failed: {e}")
            return False

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse image and extract text using OCR.

        Args:
            source: Path to image file
            **kwargs: Additional options

        Returns:
            ParserResult with OCR text
        """
        try:
            path = Path(source)
            if not await self.validate(path):
                return ParserResult(
                    success=False, error=f"Invalid image file: {source}"
                )

            # Load and preprocess image
            image = Image.open(path)

            if self.preprocess:
                image = await self._preprocess_image(image)

            # Perform OCR
            text = await asyncio.to_thread(
                pytesseract.image_to_string, image, lang=self.language
            )

            cleaned_text = self.clean_text(text)

            # Get image metadata
            metadata = {
                "width": image.width,
                "height": image.height,
                "format": image.format,
                "mode": image.mode,
                "dpi": image.info.get("dpi", (self.dpi, self.dpi)),
            }

            content = ParsedContent(
                content=cleaned_text,
                content_type=ContentType.IMAGE,
                source_path=str(path),
                metadata=metadata,
            )

            return ParserResult(success=True, contents=[content], metadata=metadata)

        except Exception as e:
            logger.exception(f"Error parsing image: {e}")
            return ParserResult(success=False, error=str(e))

    async def _preprocess_image(self, image: Image.Image) -> Image.Image:
        """
        Preprocess image for better OCR results.

        Args:
            image: PIL Image object

        Returns:
            Preprocessed image
        """
        import cv2
        import numpy as np

        # Convert to numpy array
        img_array = np.array(image)

        # Convert to grayscale if needed
        if len(img_array.shape) == 3:
            gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
        else:
            gray = img_array

        # Apply thresholding
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # Denoise
        denoised = cv2.fastNlMeansDenoising(thresh, h=10)

        # Convert back to PIL Image
        return Image.fromarray(denoised)
