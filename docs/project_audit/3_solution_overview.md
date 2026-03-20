# 3) Solution Overview: How SAGE Solves It

## High-level solution

SAGE combines:

1. **Multimodal ingestion and normalization**
2. **Knowledge graph + vector indexing in Neo4j**
3. **Hybrid retrieval (vector + graph + web)**
4. **Cited answer synthesis via LLM fallback chain**
5. **Real-time app behavior via Convex**

## End-to-end flow

### A. Document processing

1. User uploads content in frontend.
2. Convex stores file metadata/blob and triggers AI action.
3. AI service downloads/parses the file through the ingestion orchestrator.
4. Parsed content is chunked and embedded.
5. Entities are extracted and graph relationships are created.
6. Neo4j stores chunks/entities/relationships and vector data.
7. Convex receives progress/completion callbacks and updates job/document state.
8. Frontend reflects status in real time.

### B. Query answering

1. User asks a question.
2. AI service performs hybrid retrieval:
   - vector search for semantic relevance
   - graph search for relationship/context relevance
   - optional web search for fresh external context
3. Synthesizer builds answer with citations from retrieved evidence.
4. Response is persisted in Convex and rendered in UI.

## Why this architecture is effective

- **Coverage**: handles multiple source types.
- **Precision + context**: hybrid retrieval improves recall and relevance.
- **Trust**: citations and source snippets improve answer verifiability.
- **Scalability model**: separates UI/state (Convex) from AI compute (FastAPI).
- **Fallback resilience**: LLM chain reduces single-provider failure risk.

## Key implementation pillars in this repository

- `ai_service/src/ingestion/` for parser routing
- `ai_service/src/knowledge_graph/` for graph operations
- `ai_service/src/retrieval/` for retrieval logic
- `ai_service/src/generation/` for synthesis
- `convex/schema.ts` for SaaS data model
- `frontend/src/components/` for user workflows
