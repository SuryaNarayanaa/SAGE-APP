# 4) How to Run Locally

This runbook starts SAGE in local development mode (without full containerization of every layer).

## Prerequisites

- Python 3.11+
- Node.js 18+
- npm (or bun for frontend)
- Docker + Docker Compose
- Git

## 1. Clone and prepare environment

```bash
git clone <your-repo-url> SAGE
cd SAGE
cp .env.example .env
```

Fill `.env` with real values for at least:

- `NEO4J_PASSWORD`
- one LLM key (`OPENROUTER_API_KEY` or `GEMINI_API_KEY`)
- `CONVEX_URL` and `CONVEX_DEPLOY_KEY`
- `WEBHOOK_SECRET`

## 2. Start Neo4j and Ollama

```bash
docker compose up -d neo4j ollama
```

Verify:

- Neo4j browser: `http://localhost:7474`
- Ollama tags endpoint: `http://localhost:11434/api/tags`

## 3. Start AI service

```bash
cd ai_service
pip install -e .[dev]
cp .env.example .env  # if not already present in ai_service
uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
```

Verify:

- API docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

## 4. Start Convex

From repo root:

```bash
npm install
npx convex dev
```

- Authenticate if prompted.
- Copy deployment URL and ensure frontend + AI service envs use the same Convex deployment.

## 5. Start frontend

```bash
cd frontend
npm install
# create .env.local if missing and set VITE_CONVEX_URL
npm run dev
```

App URL:

- `http://localhost:5173`

## 6. Basic smoke test

1. Open app and sign in.
2. Upload a test document.
3. Confirm processing transitions to completed.
4. Ask a query and verify citation output.

## Common issues

- `AI service offline` in UI: backend not reachable on `:8000`.
- Neo4j connection errors: wrong password/port.
- Convex schema or env mismatch: rerun `npx convex dev` and verify env.
- Missing LLM key: generation falls back; if all providers fail, queries fail.
