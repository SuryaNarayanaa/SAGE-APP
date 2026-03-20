# SAGE Project Audit Documentation

This folder contains a full project-level documentation set created from a codebase audit of the SAGE repository.

## Documents

1. [1_project_overview.md](./1_project_overview.md)
   - What SAGE is
   - Product scope and capabilities
   - Core users and outcomes

2. [2_problem_statement.md](./2_problem_statement.md)
   - The main problem SAGE addresses
   - Why existing workflows fail

3. [3_solution_overview.md](./3_solution_overview.md)
   - How SAGE solves the problem
   - End-to-end ingestion, retrieval, and generation flow

4. [4_run_locally.md](./4_run_locally.md)
   - Local setup prerequisites
   - Environment configuration
   - Commands to run each component

5. [5_run_with_docker.md](./5_run_with_docker.md)
   - Docker-based setup for local development
   - Service verification and troubleshooting

6. [6_deployment_guide.md](./6_deployment_guide.md)
   - Production deployment paths
   - Checklist, hardening, and rollout sequence

7. [7_architecture_and_dataflow.md](./7_architecture_and_dataflow.md)
   - Technical architecture
   - Component boundaries and integration points

8. [8_security_testing_operations.md](./8_security_testing_operations.md)
   - Security model and current risks
   - Testing strategy and operational runbook

## Scope of the audit

- Reviewed repository-level documentation and project configuration.
- Reviewed core implementation in:
  - `ai_service/` (FastAPI + ingestion/RAG + Neo4j integration)
  - `convex/` (schema, actions, webhooks, auth, quotas/billing)
  - `frontend/` (React + Vite app and feature modules)
- Excluded dependency/vendor trees from deep code reading (`node_modules`, `.venv`, generated artifacts), while validating project-managed files and configs.

## Recommended next step

Use this folder as the source of truth for onboarding and deployment preparation, then merge key sections into root-level docs once validated by the team.
