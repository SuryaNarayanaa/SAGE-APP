"""
Web parser for scraping and extracting content from web pages.
Uses BeautifulSoup for HTML parsing and content extraction.
"""

import asyncio
from pathlib import Path
from typing import Optional
import logging
import re

import httpx
from bs4 import BeautifulSoup

from .base import BaseParser, ParserResult, ParsedContent, ContentType


logger = logging.getLogger(__name__)


class WebParser(BaseParser):
    """Parser for web pages - scrapes and extracts content."""

    supported_extensions = []  # URL-based
    content_type = ContentType.WEB

    # URL pattern
    URL_PATTERN = re.compile(
        r"^https?://"
        r"(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|"
        r"localhost|"
        r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"
        r"(?::\d+)?"
        r"(?:/?|[/?]\S+)$",
        re.IGNORECASE,
    )

    def __init__(
        self,
        timeout: int = 30,
        user_agent: str = "SAGE-Bot/1.0",
        extract_metadata: bool = True,
    ):
        """
        Initialize web parser.

        Args:
            timeout: Request timeout in seconds
            user_agent: User agent string for requests
            extract_metadata: Whether to extract page metadata
        """
        self.timeout = timeout
        self.user_agent = user_agent
        self.extract_metadata = extract_metadata

    def can_handle(self, source: str | Path) -> bool:
        """Check if source is a web URL."""
        return bool(self.URL_PATTERN.match(str(source)))

    async def validate(self, source: str | Path) -> bool:
        """Validate that the URL is accessible."""
        try:
            if not self.can_handle(source):
                return False

            async with httpx.AsyncClient() as client:
                response = await client.head(
                    str(source),
                    timeout=self.timeout,
                    follow_redirects=True,
                    headers={"User-Agent": self.user_agent},
                )
                return response.status_code == 200
        except Exception as e:
            logger.error(f"Web validation failed: {e}")
            return False

    async def parse(self, source: str | Path, **kwargs) -> ParserResult:
        """
        Parse web page and extract content.

        Args:
            source: Web URL
            **kwargs: Additional options

        Returns:
            ParserResult with extracted text
        """
        try:
            url = str(source)

            # Fetch page content
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    timeout=self.timeout,
                    follow_redirects=True,
                    headers={"User-Agent": self.user_agent},
                )
                response.raise_for_status()
                html_content = response.text

            # Parse HTML
            soup = BeautifulSoup(html_content, "html.parser")

            # Remove unwanted elements
            for element in soup(
                ["script", "style", "nav", "footer", "header", "aside", "noscript"]
            ):
                element.decompose()

            # Extract main content
            main_content = self._extract_main_content(soup)

            # Extract metadata
            metadata = {}
            if self.extract_metadata:
                metadata = self._extract_metadata(soup, url)

            content = ParsedContent(
                content=main_content,
                content_type=ContentType.WEB,
                source_path=url,
                metadata=metadata,
            )

            return ParserResult(success=True, contents=[content], metadata=metadata)

        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error fetching {source}: {e}")
            return ParserResult(
                success=False, error=f"HTTP error: {e.response.status_code}"
            )
        except Exception as e:
            logger.exception(f"Error parsing web page: {e}")
            return ParserResult(success=False, error=str(e))

    def _extract_main_content(self, soup: BeautifulSoup) -> str:
        """
        Extract main content from parsed HTML.

        Args:
            soup: BeautifulSoup object

        Returns:
            Cleaned text content
        """
        # Try to find main content container
        main_selectors = [
            "article",
            "main",
            '[role="main"]',
            ".content",
            "#content",
            ".post-content",
        ]

        for selector in main_selectors:
            main = soup.select_one(selector)
            if main:
                text = main.get_text(separator="\n", strip=True)
                if len(text) > 200:  # Reasonable content length
                    return self.clean_text(text)

        # Fallback to body content
        body = soup.find("body")
        if body:
            return self.clean_text(body.get_text(separator="\n", strip=True))

        return self.clean_text(soup.get_text(separator="\n", strip=True))

    def _extract_metadata(self, soup: BeautifulSoup, url: str) -> dict:
        """
        Extract metadata from HTML page.

        Args:
            soup: BeautifulSoup object
            url: Page URL

        Returns:
            Metadata dictionary
        """
        metadata = {"url": url}

        # Title
        title_tag = soup.find("title")
        if title_tag:
            metadata["title"] = title_tag.get_text(strip=True)

        # Meta description
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            metadata["description"] = meta_desc.get("content", "")

        # Open Graph metadata
        og_tags = soup.find_all("meta", attrs={"property": re.compile(r"^og:")})
        for tag in og_tags:
            prop = tag.get("property", "").replace("og:", "")
            content = tag.get("content", "")
            if prop and content:
                metadata[f"og_{prop}"] = content

        # Author
        author = soup.find("meta", attrs={"name": "author"})
        if author:
            metadata["author"] = author.get("content", "")

        # Published date
        date_selectors = [
            ("meta", {"property": "article:published_time"}),
            ("meta", {"name": "date"}),
            ("time", {"datetime": True}),
        ]
        for tag_name, attrs in date_selectors:
            tag = soup.find(tag_name, attrs=attrs)
            if tag:
                metadata["published_date"] = tag.get("content") or tag.get(
                    "datetime", ""
                )
                break

        return metadata
