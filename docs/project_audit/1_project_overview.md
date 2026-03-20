# 1) Project Overview: What SAGE Is

## Executive summary

SAGE (Strategic AI for Goal-Driven Enterprises) is a multimodal AI knowledge platform. It ingests user content (documents, media, web pages), transforms it into structured knowledge (chunks, entities, graph relationships), and provides cited AI answers through hybrid retrieval + generation.

## What this project includes

SAGE is a multi-component system:

- **Frontend**: React + Vite web application for document management, querying, analytics, and settings.
- **Convex backend**: Serverless data/auth/runtime layer for users, workspaces, documents, jobs, queries, quotas, and notifications.
- **Python AI service**: FastAPI service that performs parsing, chunking, embeddings, graph operations, and answer synthesis.
- **Neo4j**: Knowledge graph + vector search store.
- **Ollama/OpenRouter/Gemini**: LLM provider chain for generation fallback.

## Core capabilities

- Multimodal ingestion:
  - PDF, image OCR, audio/video transcription, web pages, YouTube, and office files.
- Knowledge graph construction:
  - Document/chunk/entity nodes and relationships in Neo4j.
- Hybrid retrieval:
  - Vector retrieval + graph retrieval + optional web search.
- Cited answer generation:
  - Query answers include citation snippets and source metadata.
- Workspace SaaS behavior:
  - Users, workspace isolation, quotas, jobs, notifications, API keys, and billing scaffolding.

## Intended users

- Teams who need searchable institutional knowledge.
- Analysts/researchers processing large document sets.
- Organizations that need traceable AI answers with references.

## Product state (based on current repo)

- Core ingestion/query graph pipeline is implemented.
- UI and backend infrastructure are substantial and usable for development.
- Production hardening is partially complete; several deployment/security defaults still need tightening before public production use.
