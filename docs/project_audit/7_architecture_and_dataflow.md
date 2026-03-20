# 7) Architecture and Data Flow

## Component architecture

## Frontend (`frontend/`)

- React 19 + TypeScript + Vite
- Route-driven product areas:
  - Dashboard
  - Knowledge Base
  - Ask SAGE
  - Insights / graph views
  - Search
  - Settings, support, auth
- Uses Convex providers for auth/state and direct API checks for AI service health.

## Convex (`convex/`)

- Serverless TS backend with schema-driven tables.
- Handles:
  - users/workspaces/auth
  - documents/chunks/entities/citations
  - query history/jobs/notifications
  - quotas/usage/billing-related data
- Exposes HTTP routes for webhook callbacks and Stripe events.

## AI Service (`ai_service/`)

- FastAPI app with middleware for:
  - rate limiting
  - observability
  - audit/security headers
  - request validation and CORS
- Primary route groups:
  - `/api` ingestion and document lifecycle
  - `/query` retrieval and generation
  - `/graph` graph extraction and visualization data
  - `/batch`, `/gdpr`, `/llm`, `/notifications`, system endpoints

## Data stores and engines

- Neo4j as graph + vector index store.
- Convex DB for app-level metadata and real-time state.
- Optional external services: Tavily, Stripe, OpenRouter, Gemini, Ollama.

## Ingestion flow (detailed)

1. File metadata in Convex.
2. Convex action triggers AI endpoint.
3. AI orchestrator resolves parser based on URL/extension/MIME.
4. Parser returns normalized text sections.
5. Graph builder performs chunking, embedding, entity extraction.
6. Neo4j persistence creates/updates graph objects.
7. AI service sends progress and completion callbacks to Convex.

## Query flow (detailed)

1. Query request arrives with workspace/user context.
2. Hybrid retriever gathers contexts from vector + graph + optional web.
3. Synthesizer produces answer + citation payload.
4. Results are persisted into Convex query/citation records.

## Integration points to pay attention to

- Naming conventions between snake_case/camelCase payloads.
- Webhook signature secret parity between Convex and AI service.
- Consistent document IDs across Convex and Neo4j.
- URL configuration for non-local deployments.
