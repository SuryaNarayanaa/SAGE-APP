import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from src.ingestion.connectors.web_parser import WebParser
from src.ingestion.connectors.base import ContentType


@pytest.fixture
def parser():
    return WebParser()


def test_can_handle(parser):
    assert parser.can_handle("http://example.com") is True
    assert parser.can_handle("https://example.com/page") is True
    assert parser.can_handle("ftp://example.com") is False
    assert parser.can_handle("/local/path/file.txt") is False


@pytest.mark.asyncio
async def test_validate_success(parser):
    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client_cls.return_value.__aenter__.return_value = mock_client

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_client.head.return_value = mock_response

        is_valid = await parser.validate("http://example.com")
        assert is_valid is True


@pytest.mark.asyncio
async def test_validate_failure(parser):
    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client_cls.return_value.__aenter__.return_value = mock_client

        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_client.head.return_value = mock_response

        is_valid = await parser.validate("http://example.com")
        assert is_valid is False


@pytest.mark.asyncio
async def test_parse_success(parser):
    html_content = """
    <html>
        <head>
            <title>Test Page</title>
        </head>
        <body>
            <main>
                <h1>Main Content</h1>
                <p>This is the content.</p>
            </main>
        </body>
    </html>
    """

    # We rely on mocked BeautifulSoup from conftest.py
    with patch("src.ingestion.connectors.web_parser.BeautifulSoup") as mock_bs:
        mock_soup = MagicMock()
        mock_bs.return_value = mock_soup

        # Mock finding main content
        mock_main = MagicMock()
        # Need content > 200 chars to be accepted by extract_main_content
        long_content = "Main Content\n" + ("This is the content. " * 20)
        mock_main.get_text.return_value = long_content

        # Configure select_one
        def select_one_side_effect(selector):
            if selector in [
                "article",
                "main",
                '[role="main"]',
                ".content",
                "#content",
                ".post-content",
            ]:
                return mock_main
            return None

        mock_soup.select_one.side_effect = select_one_side_effect

        # Mock metadata (title)
        mock_title = MagicMock()
        mock_title.get_text.return_value = "Test Page"

        # Configure find
        def find_side_effect(tag, attrs=None):
            if tag == "title":
                return mock_title
            return None

        mock_soup.find.side_effect = find_side_effect

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client_cls.return_value.__aenter__.return_value = mock_client
            mock_response = MagicMock()
            mock_response.raise_for_status.return_value = None
            mock_response.text = html_content
            mock_client.get.return_value = mock_response

            result = await parser.parse("http://example.com")

            assert result.success is True
            assert result.contents[0].content_type == ContentType.WEB
            assert "Main Content" in result.contents[0].content
            assert result.metadata["title"] == "Test Page"
