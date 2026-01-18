"""
Convex integration layer for communicating with the Convex backend.
Handles file downloads from Convex storage and webhook callbacks.
"""

import atexit
import logging
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import aiofiles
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

        # Track temp files for cleanup
        self._temp_files: list[Path] = []
        atexit.register(self._cleanup_temp_files)

    def _cleanup_temp_files(self):
        """Clean up tracked temporary files on exit."""
        if not self._temp_files:
            return

        logger.info(f"Cleaning up {len(self._temp_files)} temporary files")
        for path in self._temp_files:
            try:
                if path.exists():
                    path.unlink()
            except Exception as e:
                logger.warning(f"Failed to cleanup temp file {path}: {e}")
        self._temp_files.clear()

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

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit - ensures proper cleanup."""
        await self.close()
        return False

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
                    # Use NamedTemporaryFile for security (replaces deprecated mktemp)
                    tmp = tempfile.NamedTemporaryFile(suffix=f"_{filename}", delete=False)
                    output_path = Path(tmp.name)
                    tmp.close()
                    # Track for cleanup
                    self._temp_files.append(output_path)

                output_path.parent.mkdir(parents=True, exist_ok=True)
                # Use async file I/O to avoid blocking the event loop
                async with aiofiles.open(output_path, "wb") as f:
                    await f.write(response.content)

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

                    # Use async file I/O to avoid blocking the event loop
                    async with aiofiles.open(output_path, "wb") as f:
                        async for chunk in response.aiter_bytes(chunk_size):
                            await f.write(chunk)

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
        args: dict[str, Any] = {"documentId": document_id, "status": status}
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
            logger.error(f"Failed to call webhook: {e}")
            return False

    async def verify_api_key(self, api_key: str, key_prefix: str) -> Optional[dict]:
        """
        Verify an API key and return user context.

        Calls Convex to look up and validate the API key.

        Args:
            api_key: The full API key provided by the client
            key_prefix: First 8 characters of the key (for indexed lookup)

        Returns:
            Dictionary with user context if valid:
            {
                "key_id": str,
                "user_id": str,
                "workspace_id": str,
                "scopes": list[str],
                "is_active": bool
            }
            None if invalid or expired

        Example:
            >>> context = await client.verify_api_key("sage_abc123...", "abc123xy")
            >>> if context:
            ...     print(f"User: {context['user_id']}")
        """
        from ..auth.api_keys import hash_api_key

        try:
            # Hash the key for verification
            key_hash = hash_api_key(api_key)

            # Call Convex query to verify key
            response = await self.client.post(
                "/api/query",
                json={
                    "path": "apiKeys:verifyKey",
                    "args": {"keyPrefix": key_prefix, "keyHash": key_hash},
                },
            )
            response.raise_for_status()
            result = response.json()

            return result.get("value")

        except Exception as e:
            logger.error(f"API key verification failed: {e}")
            return None

    async def get_user_workspace_role(self, user_id: str, workspace_id: str) -> Optional[str]:
        """
        Get a user's role in a workspace.

        Args:
            user_id: User ID
            workspace_id: Workspace ID

        Returns:
            User's role ("viewer", "member", "admin", "owner") or None if not a member
        """
        try:
            response = await self.client.post(
                "/api/query",
                json={
                    "path": "workspaces:getUserRole",
                    "args": {"userId": user_id, "workspaceId": workspace_id},
                },
            )
            response.raise_for_status()
            result = response.json()
            return result.get("value")

        except Exception as e:
            logger.error(f"Failed to get workspace role: {e}")
            return None

    async def get_document(self, document_id: str) -> Optional[dict]:
        """
        Get document metadata from Convex.

        Args:
            document_id: Document ID

        Returns:
            Document data including workspace_id
        """
        try:
            response = await self.client.post(
                "/api/query",
                json={"path": "documents:get", "args": {"documentId": document_id}},
            )
            response.raise_for_status()
            result = response.json()
            return result.get("value")

        except Exception as e:
            logger.error(f"Failed to get document: {e}")
            return None

    async def save_query_result(
        self,
        query_id: str,
        answer: str,
        metadata: Optional[dict] = None,
        status: str = "completed",
    ) -> bool:
        """
        Save query result to Convex.

        Args:
            query_id: Query ID
            answer: Generated answer
            metadata: Additional metadata
            status: Query status

        Returns:
            True if successful
        """
        try:
            args = {
                "queryId": query_id,
                "answer": answer,
                "status": status,
            }
            if metadata:
                args["metadata"] = metadata

            result = await self.call_mutation("queries:updateResult", args)
            return result is not None
        except Exception as e:
            logger.error(f"Failed to save query result: {e}")
            return False

    async def save_citations(self, query_id: str, citations: list[dict]) -> bool:
        """
        Save citations for a query.

        Args:
            query_id: Query ID
            citations: List of citation objects

        Returns:
            True if successful
        """
        try:
            result = await self.call_mutation(
                "queries:saveCitations", {"queryId": query_id, "citations": citations}
            )
            return result is not None
        except Exception as e:
            logger.error(f"Failed to save citations: {e}")
            return False


# Global Convex client instance removed - use dependency injection
