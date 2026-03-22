"""
Pytest configuration and shared fixtures for SAGE AI Service tests.
"""

import asyncio
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ==================== ASYNC FIXTURES ====================


@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ==================== TEMP FILE FIXTURES ====================


@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    """Create a temporary directory for test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_text_file(temp_dir: Path) -> Path:
    """Create a sample text file for testing."""
    file_path = temp_dir / "sample.txt"
    file_path.write_text(
        """
        SAGE AI Service Test Document

        This is a sample document for testing the ingestion pipeline.
        It contains multiple paragraphs and sections.

        ## Section 1: Introduction

        The SAGE system is designed to process multimodal documents
        and extract knowledge for a Graph RAG system.

        ## Section 2: Features

        - Document parsing (PDF, images, audio, video)
        - Entity extraction and relationship detection
        - Vector and graph-based retrieval
        - LLM-powered answer generation

        ## Section 3: Architecture

        The system consists of:
        1. Ingestion layer for document processing
        2. Knowledge graph for entity storage
        3. Retrieval layer for semantic search
        4. Generation layer for answer synthesis
        """
    )
    return file_path


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    """Return minimal PDF bytes for testing (not valid PDF, just for mocking)."""
    return b"%PDF-1.4 mock pdf content"


# ==================== MOCK SETTINGS ====================


@pytest.fixture
def mock_settings():
    """Create mock settings for testing."""

    @dataclass
    class MockSettings:
        neo4j_uri: str = "bolt://localhost:7687"
        neo4j_user: str = "neo4j"
        neo4j_password: str = "test_password"
        neo4j_database: str = "neo4j"

        ollama_host: str = "http://localhost:11434"
        ollama_model: str = "smollm2:135m"
        ollama_embed_model: str = "nomic-embed-text"

        embedding_model: str = "all-MiniLM-L6-v2"
        embedding_dimensions: int = 384
        embedding_backend: str = "local"
        embedding_version: str = "test-v1"

        tavily_api_key: str = "test_key"

        convex_url: str = "http://localhost:3210"
        convex_deploy_key: str = "test_key"

        upload_dir: Path = Path("/tmp/sage/uploads")
        processed_dir: Path = Path("/tmp/sage/processed")
        temp_dir: Path = Path("/tmp/sage/temp")

        chunk_size: int = 1000
        chunk_overlap: int = 200
        min_chunk_size: int = 100

        api_host: str = "0.0.0.0"
        api_port: int = 8000
        api_debug: bool = True
        api_workers: int = 1

        max_file_size_mb: int = 100
        whisper_model: str = "base"

        vector_search_top_k: int = 10
        graph_search_depth: int = 2
        hybrid_weight_lexical: float = 0.35
        hybrid_weight_vector: float = 0.5
        hybrid_weight_graph: float = 0.3
        hybrid_weight_web: float = 0.2
        hybrid_fusion_k: int = 60

    return MockSettings()


# ==================== MOCK SERVICES ====================


@pytest.fixture
def mock_neo4j_client():
    """Create a mock Neo4j client."""
    client = AsyncMock()
    client.connect = AsyncMock()
    client.close = AsyncMock()
    client.is_connected = True

    # Mock session context manager
    session = AsyncMock()
    session.run = AsyncMock(return_value=MagicMock(data=lambda: []))
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)

    client.session = MagicMock(return_value=session)

    return client


@pytest.fixture
def mock_llm_client():
    """Create a mock LLM client."""
    client = AsyncMock()
    client.generate = AsyncMock(
        return_value=MagicMock(
            content="This is a test response from the LLM.",
            model="smollm2:135m",
            total_duration=1000000000,
            prompt_eval_count=10,
            eval_count=50,
        )
    )
    client.is_available = AsyncMock(return_value=True)
    return client


@pytest.fixture
def mock_embedding_generator():
    """Create a mock embedding generator."""
    generator = MagicMock()
    # Return 384-dim embedding (all-MiniLM-L6-v2)
    generator.generate = MagicMock(return_value=[0.1] * 384)
    generator.generate_batch = MagicMock(return_value=[[0.1] * 384, [0.2] * 384])
    return generator


@pytest.fixture
def mock_convex_client():
    """Create a mock Convex client."""
    client = AsyncMock()
    client.download_file = AsyncMock(return_value=Path("/tmp/test_file.pdf"))
    client.update_document_status = AsyncMock(return_value=True)
    client.save_chunks = AsyncMock(return_value=True)
    client.save_entities = AsyncMock(return_value=True)
    client.update_job_progress = AsyncMock(return_value=True)
    client.close = AsyncMock()
    return client


# ==================== SAMPLE DATA ====================


@pytest.fixture
def sample_chunks() -> list[dict]:
    """Return sample chunk data for testing."""
    return [
        {
            "id": "chunk_1",
            "content": "The SAGE system provides multimodal document processing.",
            "embedding": [0.1] * 384,
            "document_id": "doc_1",
            "chunk_index": 0,
            "page_number": 1,
        },
        {
            "id": "chunk_2",
            "content": "Entity extraction uses LLM-based named entity recognition.",
            "embedding": [0.2] * 384,
            "document_id": "doc_1",
            "chunk_index": 1,
            "page_number": 1,
        },
        {
            "id": "chunk_3",
            "content": "The knowledge graph stores entities and their relationships.",
            "embedding": [0.3] * 384,
            "document_id": "doc_1",
            "chunk_index": 2,
            "page_number": 2,
        },
    ]


@pytest.fixture
def sample_entities() -> list[dict]:
    """Return sample entity data for testing."""
    return [
        {
            "id": "entity_1",
            "name": "SAGE",
            "type": "SYSTEM",
            "description": "Strategic AI for Goal-Driven Enterprises",
            "aliases": ["SAGE AI", "SAGE System"],
        },
        {
            "id": "entity_2",
            "name": "Neo4j",
            "type": "TECHNOLOGY",
            "description": "Graph database for knowledge storage",
            "aliases": ["Neo4j Database"],
        },
        {
            "id": "entity_3",
            "name": "Ollama",
            "type": "TECHNOLOGY",
            "description": "Local LLM inference server",
            "aliases": [],
        },
    ]


@pytest.fixture
def sample_search_results() -> list[dict]:
    """Return sample search results for testing."""
    return [
        {
            "chunk_id": "chunk_1",
            "content": "The SAGE system provides multimodal document processing.",
            "score": 0.95,
            "document_id": "doc_1",
            "source": "vector",
        },
        {
            "chunk_id": "chunk_2",
            "content": "Entity extraction uses LLM-based named entity recognition.",
            "score": 0.88,
            "document_id": "doc_1",
            "source": "vector",
        },
    ]


# ==================== API TEST CLIENT ====================


@pytest.fixture
def test_client():
    """Create FastAPI test client."""
    from fastapi.testclient import TestClient

    # Import app with mocked dependencies
    with patch.dict(
        os.environ,
        {
            "NEO4J_URI": "bolt://localhost:7687",
            "NEO4J_PASSWORD": "test",
            "OLLAMA_HOST": "http://localhost:11434",
        },
    ):
        # We need to mock imports before importing main
        with (
            patch("src.api.main.neo4j_client"),
            patch("src.api.main.convex_client"),
            patch("src.api.main.cache_manager"),
        ):
            try:
                from src.api.main import app

                yield TestClient(app)
            except Exception:
                # If import fails, return a placeholder
                yield None


# ==================== CLEANUP ====================


@pytest.fixture(autouse=True)
async def cleanup():
    """Cleanup after each test."""
    yield
    # Any cleanup code here
