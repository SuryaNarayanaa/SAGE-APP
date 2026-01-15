# SAGE AI Service - Developer & Agent Guide

This document provides essential instructions for AI agents and developers working on the SAGE AI Service.
Follow these guidelines to ensure code quality, consistency, and stability.

## 🛠️ Build, Test, and Lint Commands

The project uses `uv` or `pip` for dependency management and `ruff` for linting/formatting.
All commands should be run from the `ai_service/` directory unless specified otherwise.

### dependency Management
- **Install Dependencies**: `pip install -e .[dev]` or `uv pip install -e .[dev]`

### Running the Application
- **Development Server**:
  ```bash
  uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
  ```
- **Production Server**:
  ```bash
  python -m src.api.main
  ```

### Testing (pytest)
- **Run All Tests**:
  ```bash
  pytest
  ```
- **Run a Single Test File**:
  ```bash
  pytest tests/test_processing/test_chunking.py
  ```
- **Run a Specific Test Case**:
  ```bash
  pytest -k "test_chunk_overlap"
  ```
- **Run with Coverage**:
  ```bash
  pytest --cov=src
  ```
- **Run Integration Tests Only**:
  ```bash
  pytest tests/integration/
  ```

### Linting & Formatting (Ruff)
- **Check Code Quality**:
  ```bash
  ruff check .
  ```
- **Fix Auto-fixable Issues**:
  ```bash
  ruff check . --fix
  ```
- **Format Code**:
  ```bash
  ruff format .
  ```

### Type Checking (MyPy)
- **Run Type Checks**:
  ```bash
  mypy .
  ```

---

## 📐 Code Style & Standards

### 1. Python Standards (Python 3.11+)
- **Type Hinting**: MUST use type hints for all function arguments and return values.
  - Prefer built-in generics: `list[str]`, `dict[str, Any]` over `List`, `Dict`.
  - Use `Optional[Type]` or `Type | None` for nullable fields.
  - Use `Pydantic` models for complex data structures and API schemas.
- **Docstrings**: All public modules, classes, and functions must have Google-style docstrings.
  - Include `Args`, `Returns`, and `Raises` sections.
- **Async/Await**: Use `async def` for all I/O bound operations (DB, API calls, file I/O).
  - Use `httpx` for async HTTP requests.
  - Use `aiofiles` or standard async file operations where applicable.

### 2. Imports & Organization
- **Sort Order** (Handled by Ruff `I`):
  1. Standard Library
  2. Third-Party Libraries
  3. Local Application Imports (`src...`)
- **Absolute Imports**: Always use absolute imports for `src` modules.
  - ✅ `from src.utils.text_utils import clean_text`
  - ❌ `from ..utils.text_utils import clean_text`

### 3. Naming Conventions
- **Variables/Functions**: `snake_case` (e.g., `process_document`, `user_id`)
- **Classes**: `PascalCase` (e.g., `DocumentProcessor`, `Neo4jClient`)
- **Constants**: `UPPER_CASE` (e.g., `MAX_RETRY_ATTEMPTS`, `DEFAULT_TIMEOUT`)
- **Private Members**: Prefix with `_` (e.g., `_connect_db`, `_internal_state`)

### 4. Error Handling
- **Specific Exceptions**: Catch specific exceptions rather than bare `Exception`.
- **Custom Exceptions**: Define domain-specific exceptions in `src/utils/exceptions.py` or module-level.
- **Logging**: Use the configured logger, not `print()`.
  ```python
  import logging
  logger = logging.getLogger(__name__)
  logger.error("Failed to process document %s: %s", doc_id, error)
  ```

### 5. Pydantic Models
- Use Pydantic V2 style (`model_config`, `Field`).
- validation should happen at the boundary (API request models).
- Domain models should be separated from API DTOs where complex logic exists.

---

## 🏗️ Architecture & Patterns

### Directory Structure
```
ai_service/
├── src/
│   ├── api/            # FastAPI routes and dependencies
│   ├── config/         # Settings (env vars) and logging
│   ├── ingestion/      # File parsing and content extraction
│   ├── processing/     # Chunking, embedding, transformation
│   ├── knowledge_graph/# Neo4j interactions and graph logic
│   ├── retrieval/      # RAG logic (Vector + Graph + Web)
│   ├── generation/     # LLM prompting and synthesis
│   └── utils/          # Helpers, retries, caching
└── tests/              # Mirror src structure
```

### Key Components
- **Ingestion Orchestrator**: Coordinates the flow from download -> parse -> chunk -> embed -> store.
- **Neo4j Client**: Handles all graph DB interactions. Use Cypher parameters for security.
- **Convex Client**: Handles communication with the Convex backend (Webhooks/API).

### Design Principles
1. **Separation of Concerns**: Keep API logic separate from business logic. Routes should call services.
2. **Dependency Injection**: Pass dependencies (clients, services) to classes/functions rather than instantiating global singletons inside them.
3. **Resilience**: Implement retries for external API calls (LLM, DB, Web Search).
4. **Configuration**: All configuration MUST come from `src.config.settings.Settings`. Do not hardcode secrets or URLs.

---

## 🧪 Testing Guidelines

- **Unit Tests**: Mock external dependencies (Neo4j, OpenAI, Convex). Test logic in isolation.
- **Integration Tests**: Test interactions between components (e.g., orchestrator -> chunker -> embedder).
- **Fixtures**: Use `conftest.py` for shared fixtures (mock clients, sample data).
- **Async Testing**: Use `@pytest.mark.asyncio` for async tests.

### Example Test
```python
@pytest.mark.asyncio
async def test_chunking_logic():
    chunker = SemanticChunker(chunk_size=100)
    text = "A" * 200
    chunks = await chunker.chunk(text)
    assert len(chunks) > 1
    assert all(len(c["content"]) <= 100 for c in chunks)
```
