"""
Integration tests for the full document processing pipeline.
"""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from starlette.requests import Request

from src.ingestion.orchestrator import IngestionOrchestrator
from src.knowledge_graph.graph_builder import GraphBuilder
from src.api.routes.ingest import process_document, ProcessRequest
from src.ingestion.connectors.base import ParserResult, ParsedContent, ContentType


def make_request() -> Request:
    """Create a minimal Starlette request object for direct route tests."""

    async def receive() -> dict[str, object]:
        return {"type": "http.request", "body": b"", "more_body": False}

    return Request(
        {"type": "http", "method": "POST", "path": "/", "headers": [], "query_string": b""},
        receive,
    )


@pytest.mark.asyncio
async def test_full_document_pipeline_success():
    """
    Test the complete flow:
    1. Download file (mocked)
    2. Parse content (orchestrator with mocked parsers)
    3. Chunk content (real chunker)
    4. Generate embeddings (mocked embedding generator)
    5. Extract entities (mocked extractor)
    6. Build graph (graph builder with mocked Neo4j)
    7. Update Convex (mocked convex client)
    """

    # 1. Mocks
    mock_convex = MagicMock()
    mock_convex.download_file = AsyncMock(return_value="/tmp/test_doc.pdf")
    mock_convex.update_document_status = AsyncMock()
    mock_convex.update_job_progress = AsyncMock()

    mock_neo4j = MagicMock()
    # Correct method names based on GraphBuilder usage
    mock_neo4j.create_document = AsyncMock(return_value="neo4j_doc_1")
    mock_neo4j.create_chunks_batch = AsyncMock(return_value=5)
    mock_neo4j.create_entities_batch = AsyncMock(return_value=1)
    mock_neo4j.link_entities_to_chunks_batch = AsyncMock()
    mock_neo4j.create_relationships_batch = AsyncMock()
    mock_neo4j.update_document_status = AsyncMock()

    # Mock embedding generator
    mock_embedder = MagicMock()
    mock_embedder.generate = AsyncMock(return_value=[0.1] * 384)
    # embed_chunks returns a list of (chunk, embedding) tuples
    mock_embedder.embed_chunks = AsyncMock(
        side_effect=lambda chunks: [(c, [0.1] * 384) for c in chunks]
    )

    # Mock LLM for entity extraction
    mock_llm = MagicMock()
    mock_llm.extract_entities = AsyncMock(
        return_value=[
            {"name": "Test Entity", "type": "CONCEPT", "description": "A test entity"}
        ]
    )

    # 2. Setup Components
    # We use real Orchestrator but patch its parsers
    orchestrator = IngestionOrchestrator()

    # Patch the PDF parser's parse method to return ParserResult
    with patch(
        "src.ingestion.connectors.pdf_parser.PDFParser.parse", new_callable=AsyncMock
    ) as mock_parse:
        mock_parse.return_value = ParserResult(
            success=True,
            contents=[
                ParsedContent(
                    content="This is a test document content for integration testing.",
                    content_type=ContentType.PDF,
                    source_path="/tmp/test_doc.pdf",
                    metadata={"pageCount": 1},
                )
            ],
            metadata={"pageCount": 1},
        )

        # Real GraphBuilder with mocked dependencies
        with (
            patch(
                "src.knowledge_graph.graph_builder.embedding_generator", mock_embedder
            ),
            patch(
                "src.knowledge_graph.graph_builder.entity_extractor"
            ) as mock_extractor_instance,
        ):
            # Setup mocked entity extractor instance (it's an instance, not a class)
            mock_extractor_instance.extract_entities_batch = AsyncMock(
                return_value=(
                    [
                        MagicMock(
                            id="e1",
                            name="Test Entity",
                            entity_type="CONCEPT",
                            source_chunk_id="neo4j_chunk_1",
                        )
                    ],  # entities
                    [],  # triples
                )
            )

            graph_builder = GraphBuilder(neo4j=mock_neo4j)

            # 3. Execute Pipeline (simulate API call)
            request = ProcessRequest(
                storageId="storage_123",
                documentId="doc_123",
                filename="test_doc.pdf",
                fileType="pdf",
            )

            # Mock tempfile to avoid actual file I/O errors with mocked path
            with patch(
                "src.api.routes.ingest.tempfile.NamedTemporaryFile"
            ) as mock_temp:
                mock_temp.return_value.__enter__.return_value.name = (
                    "/tmp/mock_file.pdf"
                )

                # Mock os.path.exists and unlink
                with patch("os.path.exists", return_value=True), patch("os.unlink"):
                    background_tasks = MagicMock()

                    response = await process_document(
                        http_request=make_request(),
                        request=request,
                        background_tasks=background_tasks,
                        convex_client=mock_convex,
                        orchestrator=orchestrator,
                        graph_builder=graph_builder,
                    )

    # 4. Verifications

    # Check if success response
    assert response.success is True
    assert response.document_id == "doc_123"

    # Check Convex update
    mock_convex.update_document_status.assert_called()
    calls = mock_convex.update_document_status.call_args_list
    assert any(call.args[1] == "completed" for call in calls), (
        "Should mark document as completed"
    )

    # Check Graph Builder calls (Neo4j interaction)
    mock_neo4j.create_document.assert_called_once()
    # Check that document was created with correct ID
    created_doc = mock_neo4j.create_document.call_args[0][0]
    assert created_doc.id == "doc_123"

    # Check Entity Extraction
    # GraphBuilder calls entity_extractor.extract_entities_batch
    mock_extractor_instance.extract_entities_batch.assert_called()
