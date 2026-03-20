# 2) Problem Statement

## The core problem

Knowledge workers operate across fragmented information sources:

- PDFs, office docs, slides, web pages, audio/video transcripts
- scattered team repositories
- weak metadata quality
- no unified semantic retrieval

Traditional keyword search is insufficient for this workload. It misses semantic intent, cross-document relationships, and traceability.

## Operational pain points

1. **Discovery failure**
   - Important information cannot be found reliably.
2. **Context fragmentation**
   - Evidence is split across formats and systems.
3. **No graph of meaning**
   - Entity relationships (people, orgs, projects, concepts) are hidden in raw text.
4. **Low trust in AI answers**
   - Answers without citations are hard to verify.
5. **High time cost**
   - Manual review and synthesis are expensive and slow.

## Why existing approaches fail

- File storage platforms provide indexing, not deep semantic grounding.
- Generic chatbots lack domain-specific ingestion and provenance.
- Most pipelines support either vector retrieval or graph retrieval, but not a robust hybrid approach with fallback providers and workspace controls.

## Business/technical requirement implied by this problem

A practical solution must provide:

- multimodal ingestion
- semantic and relationship-aware retrieval
- source-backed generation
- tenant/workspace controls
- observable processing and status
- extensibility for deployment and billing

SAGE is designed around these requirements.
