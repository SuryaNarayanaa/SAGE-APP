"""
Query API routes for search and answer generation.
Handles RAG queries, search operations, and citation retrieval.
"""

import asyncio
import json
import logging
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from ...generation.synthesizer import synthesizer
from ...knowledge_graph.neo4j_client import neo4j_client
from ...middleware.auth import get_request_user_context
from ...middleware.usage import track_usage
from ...retrieval.hybrid_retriever import hybrid_retriever
from ...services.convex_client import ConvexClient
from ..dependencies import get_convex_client

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/query", tags=["query"])


def _resolve_query_identity(
    request: Request,
    user_id: str | None,
    workspace_id: str | None,
) -> tuple[str | None, str | None]:
    """Resolve user and workspace from authenticated request context when present."""
    user_context = get_request_user_context(request)
    if user_context:
        return user_context.user_id, user_context.workspace_id
    return user_id, workspace_id


class QueryRequest(BaseModel):
    """Request for RAG query."""

    model_config = ConfigDict(populate_by_name=True)

    question: str = Field(..., description="User question")
    query_id: Optional[str] = Field(
        None, alias="queryId", description="Convex Query ID for tracking"
    )
    user_id: Optional[str] = Field(None, alias="userId")
    workspace_id: Optional[str] = Field(None, alias="workspaceId")
    document_ids: Optional[list[str]] = Field(
        None, alias="documentIds", description="Filter to specific documents"
    )
    use_web_search: bool = Field(True, alias="useWebSearch", description="Include web search")
    max_contexts: int = Field(
        5, alias="maxContexts", description="Maximum context chunks to use (default: 5)"
    )
    strict_grounding: bool = Field(
        False,
        alias="strictGrounding",
        description="Require the answer to be grounded in retrieved workspace context",
    )
    stream: bool = Field(False, description="Stream the response")
    user_model: Optional[str] = Field(None, alias="userModel", description="User's preferred model")


class NeuralQueryRequest(BaseModel):
    """Request for advanced Neural Query."""

    model_config = ConfigDict(populate_by_name=True)

    question: str = Field(..., description="User question")
    query_id: Optional[str] = Field(
        None, alias="queryId", description="Convex Query ID for tracking"
    )
    user_id: Optional[str] = Field(None, alias="userId")
    workspace_id: Optional[str] = Field(None, alias="workspaceId")
    document_ids: Optional[list[str]] = Field(
        None, alias="documentIds", description="Filter to specific documents"
    )
    expand_query: bool = Field(True, alias="expandQuery", description="Enable query expansion")
    rerank: bool = Field(True, description="Enable cross-encoder reranking")
    use_web_search: bool = Field(True, alias="useWebSearch", description="Include web search")
    max_contexts: int = Field(
        5, alias="maxContexts", description="Maximum context chunks to use (default: 5)"
    )
    strict_grounding: bool = Field(
        False,
        alias="strictGrounding",
        description="Require the answer to be grounded in retrieved workspace context",
    )
    stream: bool = Field(False, description="Stream the response")
    user_model: Optional[str] = Field(None, alias="userModel", description="User's preferred model")


class SearchRequest(BaseModel):
    """Request for search without answer generation."""

    model_config = ConfigDict(populate_by_name=True)

    query: str = Field(..., description="Search query")
    query_id: Optional[str] = Field(
        None, alias="queryId", description="Convex Query ID for tracking"
    )
    top_k: int = Field(10, alias="topK", description="Number of results")
    search_type: str = Field(
        "hybrid",
        alias="searchType",
        description="Search type: lexical, vector, graph, web, or hybrid",
    )
    use_web_search: bool = Field(
        True,
        alias="useWebSearch",
        description="Include web search when using hybrid or neural retrieval",
    )
    document_ids: Optional[list[str]] = Field(
        None, alias="documentIds", description="Filter to specific documents"
    )


class EntitySearchRequest(BaseModel):
    """Request for entity-based search."""

    model_config = ConfigDict(populate_by_name=True)

    entity_name: str = Field(..., alias="entityName", description="Entity name to search for")
    include_related: bool = Field(
        True, alias="includeRelated", description="Include related entities"
    )


class CitationResponse(BaseModel):
    """Response with citation details."""

    model_config = ConfigDict(populate_by_name=True)

    index: int
    source_type: str = Field(..., alias="sourceType")
    snippet: str
    document_id: Optional[str] = Field(None, alias="documentId")
    chunk_id: Optional[str] = Field(None, alias="chunkId")
    page_number: Optional[int] = Field(None, alias="pageNumber")
    timestamp_start: Optional[float] = Field(None, alias="timestampStart")
    timestamp_end: Optional[float] = Field(None, alias="timestampEnd")
    url: Optional[str]
    source_score: float = Field(0.0, alias="sourceScore")
    rerank_score: Optional[float] = Field(None, alias="rerankScore")
    source_title: Optional[str] = Field(None, alias="sourceTitle")
    support_span: Optional[str] = Field(None, alias="supportSpan")


class QueryResponse(BaseModel):
    """Response from RAG query."""

    model_config = ConfigDict(populate_by_name=True)

    question: str
    answer: str
    citations: list[CitationResponse]
    confidence: float
    web_answer: Optional[str] = Field(None, alias="webAnswer")
    answer_mode: str = Field(..., alias="answerMode")
    grounded: bool


class SearchResultResponse(BaseModel):
    """Response from search."""

    model_config = ConfigDict(populate_by_name=True)

    query: str
    results: list[dict]
    total_count: int = Field(..., alias="totalCount")


@router.post("/ask", response_model=QueryResponse)
async def ask_question(
    http_request: Request,
    request: QueryRequest,
    background_tasks: BackgroundTasks,
    convex_client: ConvexClient = Depends(get_convex_client),
):
    """
    Ask a question and get an answer with citations.

    Uses hybrid retrieval (vector + graph + web) to find
    relevant context, then generates an answer with LLM.
    """
    effective_user_id, effective_workspace_id = _resolve_query_identity(
        http_request, request.user_id, request.workspace_id
    )

    # Check quota
    if effective_workspace_id:
        quota = await convex_client.check_quota(
            workspace_id=effective_workspace_id, resource_type="queries", requested_quantity=1
        )
        if not quota.get("allowed", True):
            raise HTTPException(
                status_code=402,
                detail=f"Quota exceeded: {quota.get('reason', 'Query limit reached')}",
            )

    try:
        user_openrouter_key: str | None = None
        user_model = request.user_model
        if effective_user_id:
            user_prefs = await convex_client.get_user_openrouter_key(effective_user_id)
            if user_prefs:
                user_openrouter_key = user_prefs.get("apiKey")
                user_model = user_model or user_prefs.get("model")

        # Perform hybrid search
        search_result = await hybrid_retriever.search(
            query=request.question,
            use_lexical=True,
            use_vector=True,
            use_graph=True,
            use_web=request.use_web_search,
            document_ids=request.document_ids,
            top_k=request.max_contexts,
        )

        # Generate answer
        answer = await synthesizer.synthesize(
            question=request.question,
            search_result=search_result,
            max_contexts=request.max_contexts,
            strict_grounding=request.strict_grounding,
            user_openrouter_key=user_openrouter_key,
            user_model=user_model,
        )

        # Format response
        response = QueryResponse(
            question=answer.question,
            answer=answer.answer,
            citations=[
                CitationResponse(
                    index=c.index,
                    source_type=c.source_type,  # Already a string
                    snippet=c.content_snippet,
                    document_id=c.document_id,
                    chunk_id=c.chunk_id,
                    page_number=c.page_number,
                    timestamp_start=c.timestamp_start,
                    timestamp_end=c.timestamp_end,
                    url=c.url,
                    source_score=c.source_score,
                    rerank_score=c.rerank_score,
                    source_title=c.source_title,
                    support_span=c.support_span,
                )
                for c in answer.citations
            ],
            confidence=answer.confidence,
            web_answer=answer.web_answer,
            answer_mode=answer.answer_mode,
            grounded=answer.grounded,
        )

        # Save to Convex if query_id provided
        if request.query_id:
            # Save result (existing logic)
            asyncio.create_task(
                convex_client.save_query_result(
                    query_id=request.query_id,
                    answer=answer.answer,
                    metadata={
                        "retrievalMethod": "hybrid",
                        "chunksUsed": len(answer.citations),
                        "confidence": answer.confidence,
                        "model": answer.model,
                        "answerMode": answer.answer_mode,
                        "grounded": answer.grounded,
                    },
                )
            )
            # Save citations (existing logic)
            asyncio.create_task(
                convex_client.save_citations(
                    query_id=request.query_id,
                    citations=[
                        {
                            "source_type": c.source_type,
                            "snippet": c.content_snippet,
                            "document_id": c.document_id,
                            "chunk_id": c.chunk_id,
                            "page_number": c.page_number,
                            "timestamp_start": c.timestamp_start,
                            "timestamp_end": c.timestamp_end,
                            "url": c.url,
                            "score": c.source_score,
                            "rerank_score": c.rerank_score,
                            "source_title": c.source_title,
                            "support_span": c.support_span,
                        }
                        for c in answer.citations
                    ],
                )
            )

        # Track usage
        if effective_user_id and effective_workspace_id:
            background_tasks.add_task(
                track_usage,
                user_id=effective_user_id,
                workspace_id=effective_workspace_id,
                resource_type="queries",
                action="ask",
                quantity=1,
                metadata={"queryId": request.query_id},
            )

            # Also track API call
            background_tasks.add_task(
                track_usage,
                user_id=effective_user_id,
                workspace_id=effective_workspace_id,
                resource_type="api_calls",
                action="ask",
                quantity=1,
            )

        return response

    except Exception as e:
        logger.exception(f"Query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/neural-query", response_model=QueryResponse)
async def neural_query(
    http_request: Request,
    request: NeuralQueryRequest,
    background_tasks: BackgroundTasks,
    convex_client: ConvexClient = Depends(get_convex_client),
):
    """
    Advanced Neural Query with expansion and reranking.

    Provides the highest quality answers by expanding the query
    into multiple search variants and reranking the results.
    """
    effective_user_id, effective_workspace_id = _resolve_query_identity(
        http_request, request.user_id, request.workspace_id
    )

    # Check quota
    if effective_workspace_id:
        quota = await convex_client.check_quota(
            workspace_id=effective_workspace_id, resource_type="queries", requested_quantity=1
        )
        if not quota.get("allowed", True):
            raise HTTPException(
                status_code=402,
                detail=f"Quota exceeded: {quota.get('reason', 'Query limit reached')}",
            )

    try:
        user_openrouter_key: str | None = None
        user_model = request.user_model
        if effective_user_id:
            user_prefs = await convex_client.get_user_openrouter_key(effective_user_id)
            if user_prefs:
                user_openrouter_key = user_prefs.get("apiKey")
                user_model = user_model or user_prefs.get("model")

        # Perform neural search
        search_result = await hybrid_retriever.search_neural(
            query=request.question,
            expand=request.expand_query,
            rerank=request.rerank,
            use_lexical=True,
            use_web=request.use_web_search,
            document_ids=request.document_ids,
            top_k=request.max_contexts,
        )

        # Generate answer
        answer = await synthesizer.synthesize(
            question=request.question,
            search_result=search_result,
            max_contexts=request.max_contexts,
            strict_grounding=request.strict_grounding,
            user_openrouter_key=user_openrouter_key,
            user_model=user_model,
        )

        # Format response
        response = QueryResponse(
            question=answer.question,
            answer=answer.answer,
            citations=[
                CitationResponse(
                    index=c.index,
                    source_type=c.source_type,
                    snippet=c.content_snippet,
                    document_id=c.document_id,
                    chunk_id=c.chunk_id,
                    page_number=c.page_number,
                    timestamp_start=c.timestamp_start,
                    timestamp_end=c.timestamp_end,
                    url=c.url,
                    source_score=c.source_score,
                    rerank_score=c.rerank_score,
                    source_title=c.source_title,
                    support_span=c.support_span,
                )
                for c in answer.citations
            ],
            confidence=answer.confidence,
            web_answer=answer.web_answer,
            answer_mode=answer.answer_mode,
            grounded=answer.grounded,
        )

        # Save to Convex if query_id provided
        if request.query_id:
            asyncio.create_task(
                convex_client.save_query_result(
                    query_id=request.query_id,
                    answer=answer.answer,
                    metadata={
                        "retrievalMethod": "neural",
                        "chunksUsed": len(answer.citations),
                        "confidence": answer.confidence,
                        "model": answer.model,
                        "expanded": request.expand_query,
                        "reranked": request.rerank,
                        "answerMode": answer.answer_mode,
                        "grounded": answer.grounded,
                    },
                )
            )
            # Also save citations
            asyncio.create_task(
                convex_client.save_citations(
                    query_id=request.query_id,
                    citations=[
                        {
                            "source_type": c.source_type,
                            "snippet": c.content_snippet,
                            "document_id": c.document_id,
                            "chunk_id": c.chunk_id,
                            "page_number": c.page_number,
                            "timestamp_start": c.timestamp_start,
                            "timestamp_end": c.timestamp_end,
                            "url": c.url,
                            "score": c.source_score,
                            "rerank_score": c.rerank_score,
                            "source_title": c.source_title,
                            "support_span": c.support_span,
                        }
                        for c in answer.citations
                    ],
                )
            )

        # Track usage
        if effective_user_id and effective_workspace_id:
            background_tasks.add_task(
                track_usage,
                user_id=effective_user_id,
                workspace_id=effective_workspace_id,
                resource_type="queries",
                action="neural_query",
                quantity=1,
                metadata={"queryId": request.query_id},
            )

            # Also track API call
            background_tasks.add_task(
                track_usage,
                user_id=effective_user_id,
                workspace_id=effective_workspace_id,
                resource_type="api_calls",
                action="neural_query",
                quantity=1,
            )

        return response

    except Exception as e:
        logger.exception(f"Neural Query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/global-search", response_model=SearchResultResponse)
async def global_search(
    http_request: Request,
    request: SearchRequest,
    convex_client: ConvexClient = Depends(get_convex_client),
):
    """
    Comprehensive Global Search across all data sources.

    Searches Vector index, Knowledge Graph, and Web (if enabled)
    to find the most relevant information across the entire workspace.
    """
    try:
        effective_user_id, _ = _resolve_query_identity(http_request, None, None)

        # Global search uses hybrid retriever with reranking enabled by default
        result = await hybrid_retriever.search_neural(
            query=request.query,
            expand=True,
            rerank=True,
            use_lexical=True,
            use_web=request.use_web_search,
            document_ids=request.document_ids,
            top_k=request.top_k,
        )

        results = [
            {
                "content": ctx.content,
                "source": ctx.source.value,
                "score": ctx.score,
                "document_id": ctx.document_id,
                "chunk_id": ctx.chunk_id,
                "page_number": ctx.page_number,
                "url": ctx.url,
                "metadata": ctx.metadata,
            }
            for ctx in result.contexts
        ]

        # Save to Convex if query_id provided
        if request.query_id:
            asyncio.create_task(
                convex_client.save_query_result(
                    query_id=request.query_id,
                    answer="Global search results provided in metadata",
                    status="completed",
                    metadata={
                        "retrievalMethod": "global_search",
                        "resultsCount": len(results),
                        "requestedBy": effective_user_id,
                    },
                )
            )

        return SearchResultResponse(query=request.query, results=results, total_count=len(results))

    except Exception as e:
        logger.exception(f"Global search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ask-stream")
async def ask_question_stream(request: QueryRequest) -> StreamingResponse:
    """
    Ask a question with streaming response.

    Returns a stream of text chunks as they are generated.
    """

    async def generate():
        try:
            # Perform search
            search_result = await hybrid_retriever.search(
                query=request.question,
                use_lexical=True,
                use_vector=True,
                use_graph=True,
                use_web=request.use_web_search,
                document_ids=request.document_ids,
                top_k=request.max_contexts,
            )

            # Stream answer
            async for chunk in synthesizer.synthesize_streaming(
                question=request.question,
                search_result=search_result,
                max_contexts=request.max_contexts,
            ):
                yield f"data: {json.dumps({'text': chunk})}\n\n"

            yield "data: [DONE]\n\n"

        except Exception as e:
            logger.exception(f"Streaming query failed: {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@router.post("/search", response_model=SearchResultResponse)
async def search(request: SearchRequest) -> SearchResultResponse:
    """
    Search for relevant content without generating an answer.

    Returns raw search results for custom processing.
    """
    try:
        if request.search_type == "hybrid":
            result = await hybrid_retriever.search(
                query=request.query,
                use_lexical=True,
                use_web=request.use_web_search,
                document_ids=request.document_ids,
                top_k=request.top_k,
            )

            results = [
                {
                    "content": ctx.content[:500],
                    "source": ctx.source.value,
                    "score": ctx.score,
                    "document_id": ctx.document_id,
                    "chunk_id": ctx.chunk_id,
                    "page_number": ctx.page_number,
                    "url": ctx.url,
                }
                for ctx in result.contexts
            ]

        elif request.search_type == "lexical":
            from ...retrieval.lexical_search import lexical_retriever

            results_raw = await lexical_retriever.search(
                query=request.query,
                top_k=request.top_k,
                document_ids=request.document_ids,
            )
            results = [
                {
                    "content": r.chunk.content[:500],
                    "score": r.score,
                    "document_id": r.document_id,
                    "chunk_id": r.chunk.id,
                    "page_number": r.chunk.page_number,
                }
                for r in results_raw
            ]

        elif request.search_type == "vector":
            from ...retrieval.vector_search import vector_retriever

            results_raw = await vector_retriever.search(
                query=request.query,
                top_k=request.top_k,
                document_ids=request.document_ids,
            )
            results = [
                {
                    "content": r.chunk.content[:500],
                    "score": r.score,
                    "document_id": r.document_id,
                    "chunk_id": r.chunk.id,
                    "page_number": r.chunk.page_number,
                }
                for r in results_raw
            ]

        elif request.search_type == "graph":
            from ...retrieval.graph_search import graph_retriever

            result = await graph_retriever.search_by_entity(entity_name=request.query)
            results = [
                {
                    "content": chunk.content[:500],
                    "document_id": chunk.document_id,
                    "chunk_id": chunk.id,
                    "page_number": chunk.page_number,
                }
                for chunk in result.chunks[: request.top_k]
            ]

        elif request.search_type == "web":
            from ...retrieval.web_search import web_retriever

            result = await web_retriever.search(query=request.query, max_results=request.top_k)
            results = [
                {
                    "title": r.title,
                    "url": r.url,
                    "content": r.content[:500],
                    "score": r.score,
                }
                for r in result.results
            ]

        else:
            raise HTTPException(
                status_code=400, detail=f"Unknown search type: {request.search_type}"
            )

        return SearchResultResponse(query=request.query, results=results, total_count=len(results))

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/entity-search")
async def entity_search(request: EntitySearchRequest) -> dict[str, Any]:
    """
    Search based on entity relationships.

    Finds content related to a specific entity using
    the knowledge graph.
    """
    try:
        from ...retrieval.graph_search import graph_retriever

        result = await graph_retriever.search_by_entity(
            entity_name=request.entity_name, include_related=request.include_related
        )

        return {
            "entity": request.entity_name,
            "chunks": [
                {
                    "id": chunk.id,
                    "content": chunk.content[:500],
                    "document_id": chunk.document_id,
                    "page_number": chunk.page_number,
                }
                for chunk in result.chunks
            ],
            "related_entities": [
                {"id": entity.id, "name": entity.name, "type": entity.entity_type.value}
                for entity in result.entities
            ],
            "context": result.query_context,
        }

    except Exception as e:
        logger.exception(f"Entity search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/citation/{chunk_id}")
async def get_citation_context(chunk_id: str) -> dict[str, Any]:
    """
    Get full context for a citation.

    Returns the chunk content plus adjacent chunks
    and related entities for the citation modal.
    """
    try:
        context = await neo4j_client.get_chunk_context(
            chunk_id=chunk_id, include_adjacent=True, include_entities=True
        )

        if not context["chunk"]:
            raise HTTPException(status_code=404, detail="Chunk not found")

        return {
            "chunk": {
                "id": context["chunk"].id,
                "content": context["chunk"].content,
                "page_number": context["chunk"].page_number,
                "timestamp_start": context["chunk"].timestamp_start,
                "timestamp_end": context["chunk"].timestamp_end,
            },
            "document": {
                "id": context["document"].id,
                "filename": context["document"].filename,
                "file_type": context["document"].file_type,
            }
            if context["document"]
            else None,
            "adjacent_chunks": [
                {"id": c.id, "content": c.content[:200], "chunk_index": c.chunk_index}
                for c in context["adjacent_chunks"]
            ],
            "entities": [
                {"id": e.id, "name": e.name, "type": e.entity_type.value}
                for e in context["entities"]
            ],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Citation context failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
