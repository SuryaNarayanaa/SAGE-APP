# 5) How to Run Using Docker

This guide uses Docker Compose for infrastructure and (optionally) AI service runtime.

## Important note

Convex is a hosted service and is still run/deployed via `npx convex dev/deploy`; it is not fully self-hosted by this compose setup.

## Option A: Full local with compose services + local frontend/convex dev

### 1) Prepare env

```bash
cd /path/to/SAGE
cp .env.example .env
```

Populate required variables.

### 2) Start compose stack

```bash
docker compose up -d
```

Expected services in `docker-compose.yml`:

- `neo4j` (`7474`, `7687`)
- `ollama` (`11434`)
- `ai-service` (`8000`)

### 3) Validate service health

```bash
docker compose ps
docker compose logs -f ai-service
```

Quick checks:

- `http://localhost:8000/health`
- `http://localhost:7474`

### 4) Run Convex and frontend outside Docker

```bash
# repo root
npm install
npx convex dev

# in another shell
cd frontend
npm install
npm run dev
```

## Option B: Infra in Docker, AI service local

Run only:

```bash
docker compose up -d neo4j ollama
```

Then run AI service from `ai_service/` with uvicorn.

## Production compose file status

A `docker-compose.prod.yml` exists, but treat it as a baseline template:

- add TLS termination/reverse proxy
- externalize secrets
- add robust health checks/logging
- verify worker/replica settings for your host capacity

## Troubleshooting

- Container restart loops: inspect logs (`docker compose logs <service>`).
- AI service cannot access Neo4j: ensure `NEO4J_URI=bolt://neo4j:7687` inside compose network.
- Slow first LLM response: model warm-up and embedding model load.
