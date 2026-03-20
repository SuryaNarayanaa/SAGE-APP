# 8) Security, Testing, and Operations

## Security posture summary

SAGE includes useful security primitives (HMAC webhooks, middleware, auth/quota features), but deployment defaults still require hardening.

## Immediate security actions before production

1. Set `REQUIRE_AUTH=true` in AI service.
2. Set `API_DEBUG=false`.
3. Replace all default secrets/passwords.
4. Restrict CORS to known frontend origins.
5. Ensure webhook signature verification is mandatory and shared secret is rotated.
6. Move API keys/secrets to managed secret storage.

## Observability and operations

Current project has:

- health endpoint and service stats
- Prometheus instrumentation
- structured logging utilities
- maintenance endpoints for graph consistency and cleanup

Recommended operational baseline:

- monitor `/health` and `/metrics`
- add alerting on query latency, provider failure, and webhook errors
- backup Neo4j periodically
- document incident response for failed ingestion jobs

## Testing approach in repository

- Unit tests across ingestion, retrieval, middleware, services, auth.
- API-focused tests in `tests/test_api/`.
- Integration test coverage in `tests/test_integration/`.
- Load test scaffold with Locust in `tests/load/`.

Recommended release gate:

1. run all tests
2. run lint (`ruff check`) and format check
3. run typing checks (`mypy`)
4. run a small E2E smoke test suite

## Known operational/documentation drift areas

- some docs still mention Next.js while frontend is Vite.
- some URLs are hardcoded to localhost and must be parameterized for production.
- production compose setup is a starting point, not a complete platform deployment.

## Final recommendation

Treat this repo as a strong development foundation. For production, complete hardening, configuration cleanup, and deployment standardization first.
