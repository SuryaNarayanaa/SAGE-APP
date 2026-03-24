"""
Enhanced ingestion pipeline with full job tracking, Convex integration,
and comprehensive document processing.
"""

import asyncio
import logging
import os
import uuid
from pathlib import Path
from typing import Optional

from ..api.dependencies import get_convex_client, get_orchestrator
from ..generation.summarization import document_summarizer

# from ..ingestion.orchestrator import orchestrator
from ..knowledge_graph.graph_builder import graph_builder
from ..processing.chunking import Chunk, ChunkingStrategy, get_chunker
from ..processing.embeddings import embedding_generator

# from ..services.convex_client import ConvexChunk, convex_client
from ..services.convex_client import ConvexChunk
from ..services.job_manager import Job, JobStep, job_manager
from ..utils.cache import cache_manager
from ..utils.resilience import NETWORK_RETRY, retry_async

logger = logging.getLogger(__name__)


class EnhancedIngestionPipeline:
    """
    Complete document ingestion pipeline with:
    - Convex integration for file download and callbacks
    - Job tracking with progress updates
    - Error handling with retries
    - Caching for embeddings
    - Document summarization
    """

    def __init__(
        self,
        sync_to_convex: bool = True,
        generate_summary: bool = True,
        extract_entities: bool = True,
        chunking_strategy: ChunkingStrategy = ChunkingStrategy.PARAGRAPH,
    ):
        """
        Initialize pipeline.

        Args:
            sync_to_convex: Sync results to Convex
            generate_summary: Generate document summary
            extract_entities: Extract entities for KG
            chunking_strategy: Strategy for text chunking (paragraph, semantic, or fixed)
        """
        self.sync_to_convex = sync_to_convex
        self.generate_summary = generate_summary
        self.extract_entities = extract_entities
        self.chunking_strategy = chunking_strategy
        self._chunker = get_chunker(chunking_strategy)

    async def process_from_convex(
        self, document_id: str, storage_id: str, filename: str, file_type: str
    ) -> Job:
        """
        Process a document from Convex storage.

        Full pipeline: download -> parse -> chunk -> embed -> graph -> summarize

        Args:
            document_id: Convex document ID
            storage_id: Convex storage ID
            filename: Original filename
            file_type: File type

        Returns:
            Completed Job
        """
        # Create job
        job = await job_manager.create_job(document_id)
        await job_manager.start_job(job.id)

        try:
            # Step 1: Download from Convex
            await job_manager.update_progress(
                job.id, JobStep.DOWNLOADING, 0, f"Downloading {filename}..."
            )

            file_path = await retry_async(
                self._download_file, storage_id, filename, config=NETWORK_RETRY
            )

            if not file_path:
                raise Exception("Failed to download file from Convex")

            await job_manager.update_progress(job.id, JobStep.DOWNLOADING, 100, "Download complete")

            try:
                # Step 2: Parse
                await job_manager.update_progress(job.id, JobStep.PARSING, 0, "Parsing document...")

                result = await get_orchestrator().process(file_path)

                if not result.success:
                    raise Exception(f"Parsing failed: {result.error}")

                await job_manager.update_progress(
                    job.id, JobStep.PARSING, 100, f"Parsed {len(result.contents)} sections"
                )

                # Step 3: Chunk
                await job_manager.update_progress(
                    job.id, JobStep.CHUNKING, 0, "Chunking content..."
                )

                all_chunks = []
                use_semantic = self.chunking_strategy == ChunkingStrategy.SEMANTIC

                for i, content in enumerate(result.contents):
                    # Use async chunking for semantic, sync for others
                    if use_semantic and hasattr(self._chunker, "chunk_text"):
                        chunks = await self._chunker.chunk_text(
                            text=content.content,
                            document_id=document_id,
                            page_number=content.page_number,
                        )
                    else:
                        chunks = self._chunker.chunk_text(
                            text=content.content,
                            document_id=document_id,
                            page_number=content.page_number,
                        )

                    # Add timestamp info for audio/video
                    if content.timestamp_start is not None:
                        for chunk in chunks:
                            chunk.timestamp_start = content.timestamp_start
                            chunk.timestamp_end = content.timestamp_end

                    all_chunks.extend(chunks)

                    progress = (i + 1) / len(result.contents) * 100
                    await job_manager.update_progress(
                        job.id, JobStep.CHUNKING, progress, f"Chunked {len(all_chunks)} segments"
                    )

                # Step 4: Embed with caching
                await job_manager.update_progress(
                    job.id, JobStep.EMBEDDING, 0, "Generating embeddings..."
                )

                embeddings = await self._generate_embeddings_cached(all_chunks, job.id)

                await job_manager.update_progress(
                    job.id, JobStep.EMBEDDING, 100, f"Generated {len(embeddings)} embeddings"
                )

                # Step 5: Build Knowledge Graph
                await job_manager.update_progress(
                    job.id, JobStep.GRAPH_BUILDING, 0, "Building knowledge graph..."
                )

                kg_result = await graph_builder.build_from_parser_result(
                    result=result,
                    document_id=document_id,
                    filename=filename,
                    file_type=file_type,
                    convex_document_id=document_id,
                    convex_storage_id=storage_id,
                    extract_entities=self.extract_entities,
                )

                await job_manager.update_progress(
                    job.id,
                    JobStep.GRAPH_BUILDING,
                    100,
                    f"Created {kg_result.chunk_count} chunks, {kg_result.entity_count} entities",
                )

                # Step 6: Generate Summary
                summary = None
                if self.generate_summary:
                    await job_manager.update_progress(
                        job.id, JobStep.INDEXING, 0, "Generating summary..."
                    )

                    summary = await document_summarizer.summarize_document(
                        document_id=document_id, chunks=all_chunks
                    )

                    await job_manager.update_progress(
                        job.id, JobStep.INDEXING, 100, "Summary generated"
                    )

                # Step 7: Sync to Convex
                if self.sync_to_convex:
                    await job_manager.update_progress(
                        job.id, JobStep.FINALIZING, 0, "Syncing to Convex..."
                    )

                    await self._sync_to_convex(
                        document_id=document_id,
                        chunks=all_chunks,
                        embeddings=embeddings,
                        summary=summary,
                    )

                    await job_manager.update_progress(
                        job.id, JobStep.FINALIZING, 100, "Sync complete"
                    )

                # Complete job
                result_data = {
                    "chunk_count": len(all_chunks),
                    "entity_count": kg_result.entity_count,
                    "has_summary": summary is not None,
                }

                await job_manager.complete_job(job.id, result_data)
                return job

            finally:
                # Clean up temp file
                if file_path and os.path.exists(file_path):
                    os.unlink(file_path)

        except Exception as e:
            logger.exception(f"Pipeline failed: {e}")
            await job_manager.fail_job(job.id, str(e))
            return job

    async def _download_file(self, storage_id: str, filename: str) -> Optional[Path]:
        """Download file from Convex storage."""
        from ..config.settings import settings

        output_path = settings.temp_dir / f"{storage_id}_{filename}"

        success = await get_convex_client().download_file_streaming(storage_id, output_path)

        if success:
            return output_path
        return None

    async def _generate_embeddings_cached(
        self, chunks: list[Chunk], job_id: str
    ) -> list[list[float]]:
        """Generate embeddings with caching."""
        embeddings = []
        texts = [c.content for c in chunks]
        await embedding_generator.ensure_backend_selected()
        embedding_provider = embedding_generator.provider_name
        embedding_model = embedding_generator.active_model_name
        embedding_version = embedding_generator.embedding_version

        # Check cache
        cached = await cache_manager.embeddings.get_batch(
            texts,
            provider=embedding_provider,
            model=embedding_model,
            version=embedding_version,
        )

        # Find uncached
        uncached_indices = []
        uncached_texts = []

        for i, text in enumerate(texts):
            if cached.get(text) is not None:
                embeddings.append(cached[text])
            else:
                uncached_indices.append(i)
                uncached_texts.append(text)
                embeddings.append(None)  # Placeholder

        # Generate uncached embeddings
        if uncached_texts:
            new_embeddings = await embedding_generator.embed_texts(uncached_texts)

            # Update cache and results
            for idx, embedding in zip(uncached_indices, new_embeddings):
                embeddings[idx] = embedding
                await cache_manager.embeddings.set(
                    texts[idx],
                    embedding,
                    provider=embedding_provider,
                    model=embedding_model,
                    version=embedding_version,
                )

            # Update progress
            progress = len(uncached_texts) / len(texts) * 100
            await job_manager.update_progress(
                job_id,
                JobStep.EMBEDDING,
                progress,
                f"Generated {len(new_embeddings)} new embeddings",
            )

        return embeddings

    async def _sync_to_convex(
        self, document_id: str, chunks: list[Chunk], embeddings: list[list[float]], summary
    ):
        """Sync processed data back to Convex."""
        # Convert chunks to Convex format
        convex_chunks = []
        for chunk, embedding in zip(chunks, embeddings):
            convex_chunks.append(
                ConvexChunk(
                    content=chunk.content,
                    embedding=embedding,
                    page_number=chunk.page_number,
                    timestamp_start=chunk.timestamp_start,
                    timestamp_end=chunk.timestamp_end,
                    chunk_index=chunk.chunk_index,
                )
            )

        # Save chunks
        convex_client = get_convex_client()
        await convex_client.save_chunks(document_id, convex_chunks)

        # Update document status with metadata
        metadata = {"chunk_count": len(chunks), "processed": True}

        if summary:
            metadata["summary"] = summary.abstractive_summary
            metadata["topics"] = summary.topics
            metadata["key_points"] = summary.key_points[:3]

        await convex_client.update_document_status(document_id, "completed", metadata=metadata)

    async def process_url(self, url: str, document_id: Optional[str] = None) -> Job:
        """
        Process a URL (web page or YouTube).

        Args:
            url: URL to process
            document_id: Optional document ID

        Returns:
            Completed Job
        """
        document_id = document_id or str(uuid.uuid4())
        job = await job_manager.create_job(document_id)
        await job_manager.start_job(job.id)

        try:
            await job_manager.update_progress(job.id, JobStep.PARSING, 0, f"Fetching {url}...")

            result = await get_orchestrator().process(url)

            if not result.success:
                raise Exception(f"URL processing failed: {result.error}")

            # Determine file type
            if "youtube" in url.lower() or "youtu.be" in url.lower():
                file_type = "youtube"
            else:
                file_type = "web"

            filename = result.metadata.get("title", url[:50])

            await job_manager.update_progress(job.id, JobStep.PARSING, 100, f"Parsed: {filename}")

            # Continue with chunking, embedding, etc.
            # ... (similar to process_from_convex)

            # For simplicity, use graph_builder directly
            kg_result = await graph_builder.build_from_parser_result(
                result=result,
                document_id=document_id,
                filename=filename,
                file_type=file_type,
                extract_entities=self.extract_entities,
            )

            await job_manager.complete_job(
                job.id,
                {
                    "chunk_count": kg_result.chunk_count,
                    "entity_count": kg_result.entity_count,
                    "source": url,
                },
            )

            return job

        except Exception as e:
            logger.exception(f"URL processing failed: {e}")
            await job_manager.fail_job(job.id, str(e))
            return job

    async def process_batch(self, items: list[dict], max_concurrent: int = 3) -> list[Job]:
        """
        Process multiple documents/URLs in batch.

        Args:
            items: List of items with 'type' (convex/url) and parameters
            max_concurrent: Maximum concurrent processing

        Returns:
            List of Jobs
        """
        semaphore = asyncio.Semaphore(max_concurrent)

        async def process_one(item: dict) -> Job:
            async with semaphore:
                if item.get("type") == "convex":
                    return await self.process_from_convex(
                        document_id=item["document_id"],
                        storage_id=item["storage_id"],
                        filename=item["filename"],
                        file_type=item["file_type"],
                    )
                elif item.get("type") == "url":
                    return await self.process_url(
                        url=item["url"], document_id=item.get("document_id")
                    )
                else:
                    raise ValueError(f"Unknown item type: {item.get('type')}")

        tasks = [process_one(item) for item in items]
        return await asyncio.gather(*tasks, return_exceptions=True)


# Default pipeline instance
pipeline = EnhancedIngestionPipeline()
