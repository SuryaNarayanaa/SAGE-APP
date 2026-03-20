# 6) Deployment Guide

This document provides a practical deployment sequence for SAGE.

## Deployment targets

- **Frontend**: static hosting (Vercel/Netlify/S3+CloudFront)
- **Convex**: `npx convex deploy` (hosted backend)
- **AI service**: containerized FastAPI on VM/Kubernetes/Cloud Run/ECS
- **Neo4j**: managed (Aura) or self-hosted container/VM

## Pre-deployment hardening checklist

1. Security defaults
   - set `API_DEBUG=false`
   - set `REQUIRE_AUTH=true`
   - set strong `WEBHOOK_SECRET`
   - set strong `NEO4J_PASSWORD`
2. CORS
   - set `CORS_ORIGINS` to exact production frontend URL(s)
3. Provider keys
   - OpenRouter/Gemini/Jina/Tavily configured
4. Convex and Stripe envs
   - webhook secrets, OAuth keys, Stripe keys/price IDs
5. Runtime config
   - remove hardcoded localhost URLs from deployment configs

## Step-by-step deployment

### Step 1: Deploy Convex

```bash
cd /path/to/SAGE
npx convex deploy
```

Set environment variables in Convex dashboard:

- OAuth provider keys
- `WEBHOOK_SECRET`
- Stripe secrets and price IDs
- `CONVEX_SITE_URL`

### Step 2: Deploy Neo4j

- Prefer Neo4j Aura for production simplicity.
- Store credentials securely in AI service secrets.

### Step 3: Deploy AI service

Build image from `ai_service/Dockerfile` and deploy to your compute target.

Required production env vars include:

- Neo4j connection settings
- LLM/embedding keys
- Convex URL and deploy key
- webhook secret
- API debug/auth/cors settings

### Step 4: Deploy frontend

Build and deploy `frontend/`.

Ensure frontend runtime variables point to:

- production Convex URL
- production AI service URL (if directly called)

### Step 5: Configure webhooks and smoke test

- Verify Convex HTTP routes receive signed payloads from AI service.
- Run end-to-end test:
  1. upload file
  2. confirm processing
  3. run query
  4. validate citations and UI updates

## Rollback strategy

- Keep previous AI service image tag ready.
- Keep previous frontend deployment version.
- Avoid destructive schema changes without migration plan.
- Use maintenance endpoints carefully; backup Neo4j before major cleanup jobs.

## Monitoring baseline

- scrape `/metrics` from AI service
- monitor `/health` and query latency
- track webhook failures in Convex logs
- watch Neo4j memory/connection utilization
