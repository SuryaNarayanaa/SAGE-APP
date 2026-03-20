# SAGE Master Project Guide

This is a consolidated, detailed explanation of the repository and platform behavior.

## 1. What the project is about

SAGE is an enterprise-oriented knowledge intelligence system that turns unstructured multimodal content into a searchable, graph-structured, citation-backed AI assistant experience.

At a practical level, SAGE gives teams:

- document ingestion across many formats
- semantic retrieval over those documents
- relationship exploration via a knowledge graph
- answer generation with source citations
- workspace-aware SaaS features (users, roles, quotas, usage, billing scaffolding)

## 2. The problem it solves

Organizations struggle with:

- information scattered across many file types and tools
- low-quality keyword retrieval
- inability to connect concepts/entities across documents
- unreliable AI answers without traceable evidence

SAGE addresses this by combining structured graph storage with semantic retrieval and evidence-driven generation.

## 3. The solution this project provides

### Technical solution stack

- **Frontend**: React/Vite application for user workflows.
- **Convex backend**: real-time app model, auth, jobs, records, notifications.
- **AI service**: FastAPI service for ingestion, retrieval, and generation pipelines.
- **Neo4j**: graph + vector storage for advanced retrieval.

### Retrieval/generation strategy

SAGE uses a hybrid model:

- vector search for semantic similarity
- graph traversal for relational context
- optional web retrieval for freshness
- synthesis through an LLM provider fallback chain

### Why this is stronger than single-mode RAG

- improves answer coverage and relevance
- keeps relational meaning in graph structure
- supports provenance/citations
- decouples user-facing app state from heavy AI compute

## 4. How to run locally

See: `4_run_locally.md`

Quick sequence:

1. configure `.env`
2. start Neo4j + Ollama
3. run AI service with uvicorn
4. run `npx convex dev`
5. run frontend dev server

## 5. How to run with Docker

See: `5_run_with_docker.md`

Quick sequence:

1. `docker compose up -d`
2. validate `neo4j`, `ollama`, `ai-service`
3. run Convex dev + frontend locally

## 6. Steps to deploy

See: `6_deployment_guide.md`

Practical order:

1. harden env/security defaults
2. deploy Convex and configure env vars
3. deploy Neo4j (managed preferred)
4. deploy AI service container
5. deploy frontend
6. run smoke tests and enable monitoring

## 7. Additional aspects included in this doc set

- architecture/dataflow deep dive
- security/testing/operations status
- deployment hardening considerations

## 8. Important implementation notes for maintainers

- Keep Convex and AI-service payload contracts aligned (case conventions and field names).
- Keep webhook secrets synchronized across systems.
- Replace localhost assumptions for production runtime.
- Run consistency/cleanup maintenance endpoints with backups in place.

## 9. Suggested next documentation cleanup

After team review, merge this audit set into root docs and remove duplicate/outdated setup sections to maintain a single authoritative runbook.
