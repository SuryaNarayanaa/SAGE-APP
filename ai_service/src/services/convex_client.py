"""
Convex integration layer for communicating with the Convex backend.
Handles file downloads from Convex storage and webhook callbacks.
"""

import asyncio
from typing import Optional, Any
from dataclasses import dataclass
import logging
import tempfile
import os
from pathlib import Path

import httpx

from ..config.settings import settings


logger = logging.getLogger(__name__)


@dataclass
class ConvexDocument:
    """Document metadata from Convex."""

    id: str
    filename: str
    file_type: str
    storage_id: str
    status: str
    metadata: dict


@dataclass
class ConvexChunk:
    """Chunk data to send back to Convex."""

    content: str
    embedding: list[float]
    page_number: Optional[int] = None
    timestamp_start: Optional[float] = None
    timestamp_end: Optional[float] = None
    bounding_box: Optional[dict] = None
    chunk_index: int = 0


class ConvexClient:
    """
    Client for communicating with Convex backend.
    Handles storage downloads and mutation callbacks.
    """

    def __init__(
        self,
        convex_url: Optional[str] = None,
        deploy_key: Optional[str] = None,
        timeout: int = 60,
    ):
        """
        Initialize Convex client.

        Args:
            convex_url: Convex deployment URL
            deploy_key: Convex deployment key for authentication
            timeout: Request timeout in seconds
        """
        self.convex_url = convex_url or settings.convex_url
        self.deploy_key = deploy_key or settings.convex_deploy_key
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Get HTTP client."""
        if self._client is None:
            headers = {}
            if self.deploy_key:
                headers["Authorization"] = f"Bearer {self.deploy_key}"

            self._client = httpx.AsyncClient(
                base_url=self.convex_url, headers=headers, timeout=self.timeout
            )
        return self._client

    async def close(self):
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def get_storage_url(self, storage_id: str) -> Optional[str]:
        """
        Get the download URL for a file in Convex storage.

        Args:
            storage_id: Convex storage ID

        Returns:
            Download URL or None
        """
        try:
            response = await self.client.post(
                "/api/query", json={"path": "storage:getUrl", "args": {"storageId": storage_id}}
            )
            response.raise_for_status()
            result = response.json()
            return result.get("value")
        except Exception as e:
            logger.error(f"Failed to get storage URL: {e}")
            return None

    async def download_file(
        self, storage_id: str, output_dir: Optional[Path] = None
    ) -> Optional[Path]:
        """
        Download a file from Convex storage.

        Args:
            storage_id: Convex storage ID
            output_dir: Directory to save file (uses temp if None)

        Returns:
            Path to downloaded file or None
        """
        try:
            # Get download URL
            url = await self.get_storage_url(storage_id)
            if not url:
                logger.error(f"No URL for storage ID: {storage_id}")
                return None

            # Download file
            async with httpx.AsyncClient() as download_client:
                response = await download_client.get(url)
                response.raise_for_status()

                # Determine filename from headers or URL
                content_disposition = response.headers.get("content-disposition", "")
                if "filename=" in content_disposition:
                    filename = content_disposition.split("filename=")[1].strip('"')
                else:
                    filename = storage_id

                # Save to output directory
                if output_dir:
                    output_path = output_dir / filename
                else:
                    output_path = Path(tempfile.mktemp(suffix=f"_{filename}"))

                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(response.content)

                logger.info(f"Downloaded file to: {output_path}")
                return output_path

        except Exception as e:
            logger.error(f"Failed to download file: {e}")
            return None

    async def download_file_streaming(
        self, storage_id: str, output_path: Path, chunk_size: int = 8192
    ) -> bool:
        """
        Download a large file using streaming to handle memory limits.

        Args:
            storage_id: Convex storage ID
            output_path: Path to save file
            chunk_size: Chunk size for streaming

        Returns:
            True if successful
        """
        try:
            url = await self.get_storage_url(storage_id)
            if not url:
                return False

            async with httpx.AsyncClient() as download_client:
                async with download_client.stream("GET", url) as response:
                    response.raise_for_status()

                    output_path.parent.mkdir(parents=True, exist_ok=True)

                    with open(output_path, "wb") as f:
                        async for chunk in response.aiter_bytes(chunk_size):
                            f.write(chunk)

            logger.info(f"Streamed file to: {output_path}")
            return True

        except Exception as e:
            logger.error(f"Failed to stream file: {e}")
            return False

    async def call_mutation(self, mutation_path: str, args: dict) -> Optional[Any]:
        """
        Call a Convex mutation.

        Args:
            mutation_path: Path to mutation (e.g., "documents:updateStatus")
            args: Mutation arguments

        Returns:
            Mutation result or None
        """
        try:
            response = await self.client.post(
                "/api/mutation", json={"path": mutation_path, "args": args}
            )
            response.raise_for_status()
            return response.json().get("value")
        except Exception as e:
            logger.error(f"Mutation failed ({mutation_path}): {e}")
            return None

    async def update_document_status(
        self,
        document_id: str,
        status: str,
        error: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> bool:
        """
        Update document processing status in Convex.

        Args:
            document_id: Convex document ID
            status: New status
            error: Error message if failed
            metadata: Additional metadata

        Returns:
            True if successful
        """
        args = {"documentId": document_id, "status": status}
        if error:
            args["error"] = error
        if metadata:
            args["metadata"] = metadata

        result = await self.call_mutation("documents:updateStatus", args)
        return result is not None

    async def delete_document(self, document_id: str) -> bool:
        """
        Delete a document from Convex.

        Args:
            document_id: Convex document ID

        Returns:
            True if successful
        """
        try:
            result = await self.call_mutation(
                "documents:deleteDocument",
                {
                    "documentId": document_id,
                    "skipAIServiceCleanup": True,  # Avoid circular call back to AI service
                },
            )
            return result is not None
        except Exception as e:
            logger.error(f"Failed to delete document from Convex: {e}")
            return False

    async def save_chunks(self, document_id: str, chunks: list[ConvexChunk]) -> bool:
        """
        Save processed chunks to Convex.

        Args:
            document_id: Convex document ID
            chunks: List of chunks to save

        Returns:
            True if successful
        """
        try:
            chunk_data = []
            for chunk in chunks:
                data = {
                    "content": chunk.content,
                    "embedding": chunk.embedding,
                    "chunkIndex": chunk.chunk_index,
                }
                if chunk.page_number is not None:
                    data["pageNumber"] = chunk.page_number
                if chunk.timestamp_start is not None:
                    data["timestampStart"] = chunk.timestamp_start
                if chunk.timestamp_end is not None:
                    data["timestampEnd"] = chunk.timestamp_end
                if chunk.bounding_box:
                    data["boundingBox"] = chunk.bounding_box

                chunk_data.append(data)

            result = await self.call_mutation(
                "chunks:saveChunks", {"documentId": document_id, "chunks": chunk_data}
            )
            return result is not None

        except Exception as e:
            logger.error(f"Failed to save chunks: {e}")
            return False

    async def save_entities(self, document_id: str, entities: list[dict]) -> bool:
        """
        Save extracted entities to Convex.

        Args:
            document_id: Convex document ID
            entities: List of entities

        Returns:
            True if successful
        """
        result = await self.call_mutation(
            "entities:saveEntities", {"documentId": document_id, "entities": entities}
        )
        return result is not None

    async def update_job_progress(
        self, document_id: str, step: str, progress: float, message: Optional[str] = None
    ) -> bool:
        """
        Update job progress in Convex for real-time UI updates.

        Args:
            document_id: Convex document ID
            step: Current processing step
            progress: Progress percentage (0-100)
            message: Optional status message

        Returns:
            True if successful
        """
        args = {"documentId": document_id, "step": step, "progress": progress}
        if message:
            args["message"] = message

        result = await self.call_mutation("jobs:updateProgress", args)
        return result is not None

    async def save_query_result(
        self,
        query_id: str,
        answer: str,
        status: str = "completed",
        metadata: Optional[dict] = None,
    ) -> bool:
        """
        Save query result back to Convex.

        Args:
            query_id: Convex query ID
            answer: Generated answer
            status: Query status
            metadata: Additional metadata (retrieval method, etc.)

        Returns:
            True if successful
        """
        import time

        args = {
            "queryId": query_id,
            "answer": answer,
            "status": status,
        }
        if metadata:
            args["metadata"] = metadata

        result = await self.call_mutation("queries:updateQuery", args)
        return result is not None

    async def save_citations(self, query_id: str, citations: list[dict]) -> bool:
        """
        Save query citations back to Convex.

        Args:
            query_id: Convex query ID
            citations: List of citations to save

        Returns:
            True if successful
        """
        formatted_citations = []
        for citation in citations:
            formatted = {
                "queryId": query_id,
                "sourceType": citation.get("source_type", "unknown"),
                "sourceFile": citation.get("source_file", "unknown"),
                "snippet": citation.get("snippet", ""),
                "relevanceScore": citation.get("score", 0.0),
            }
            if citation.get("document_id"):
                formatted["documentId"] = citation["document_id"]
            if citation.get("chunk_id"):
                formatted["chunkId"] = citation["chunk_id"]
            if citation.get("page_number") is not None:
                formatted["pageNumber"] = citation["page_number"]
            if citation.get("timestamp_start") is not None:
                formatted["timestampStart"] = citation["timestamp_start"]
            if citation.get("timestamp_end") is not None:
                formatted["timestampEnd"] = citation["timestamp_end"]
            if citation.get("url"):
                formatted["url"] = citation["url"]

            formatted_citations.append(formatted)

        result = await self.call_mutation(
            "citations:createCitations", {"citations": formatted_citations}
        )
        return result is not None


# Singleton instance
convex_client = ConvexClient()
