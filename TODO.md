# SAGE - TODO List

> **Last Updated**: January 19, 2026 (Testing infrastructure progress - parser tests completed)
> 
> This document contains ALL incomplete items from the comprehensive roadmap.
> Tasks are organized by priority and category.

---

## 🔴 CRITICAL - Security & Data Integrity

### Resource Leaks & Race Conditions

#### 1. Race Condition in Document Processing ✅
- **Location**: `convex/documents.ts:199`
- **Issue**: `runAfter(0)` can cause concurrent updates
- **Risk**: Document status inconsistency, duplicate processing
- **Impact**: MEDIUM - Documents may be processed multiple times
- **Fix**: Change to `runAfter(100, ...)` for minimum 100ms delay
- **Status**: FIXED

#### 2. Temp File Resource Leaks ✅
- **Location**: `ai_service/src/ingestion/orchestrator.py`
- **Issue**: Temp files created but not always cleaned up
- **Risk**: Disk space exhaustion, server crash
- **Impact**: MEDIUM - Server will run out of disk space over time
- **Fix**: Implement cleanup tracking with `atexit` or context managers
- **Status**: FIXED

#### 3. Neo4j Sessions Not Always Closed ✅
- **Location**: Multiple files in `ai_service/src/knowledge_graph/`
- **Issue**: Some Cypher queries don't use context manager
- **Risk**: Connection leak, database connection limit reached
- **Impact**: MEDIUM - Neo4j will refuse new connections
- **Fix**: Ensure all Neo4j queries use `async with session:` pattern
- **Status**: VERIFIED (No issues found)

---

## 🟠 HIGH PRIORITY - API Contract & Spec Compliance

### Endpoint Mismatches

#### 1. Wrong Endpoint URLs ✅
- **Specification**: `POST /api/process`
- **Implementation**: `POST /ingest/process`
- **Impact**: Frontend can't communicate with backend correctly
- **Fix**: Rename router prefix from `/ingest` to `/api`
- **Status**: FIXED

#### 2. Missing Required Endpoints ✅

##### 2.1 POST /api/extract-entities ✅
- **Status**: IMPLEMENTED
- **Specified in**: PYTHON_BACKEND_SPECIFICATION.md (lines 264-303)
- **Purpose**: Standalone entity extraction endpoint
- **Priority**: MEDIUM

##### 2.2 POST /api/build-graph ✅
- **Status**: IMPLEMENTED
- **Specified in**: PYTHON_BACKEND_SPECIFICATION.md (lines 307-359)
- **Purpose**: Build knowledge graph from existing chunks
- **Priority**: MEDIUM

#### 3. Field Name Inconsistencies ✅
- **Issue**: Specification uses camelCase, implementation uses snake_case
- **Impact**: Data serialization errors, API contract mismatch
- **Examples**: `documentId` vs `document_id`, `chunkIndex` vs `chunk_index`
- **Fix**: Use Pydantic `alias` with `populate_by_name = True`
- **Status**: FIXED (in all routes: ingest, query, graph, llm, batch, notifications)

---

## 🟡 MEDIUM PRIORITY - Code Quality

### Type Hints & Docstrings

#### 1. Missing Type Hints
**Files Affected**:
- `ai_service/src/api/main.py` (lines 48, 256, 274, 327, 356)
- `ai_service/src/knowledge_graph/graph_builder.py` (lines 217, 248)
- `ai_service/src/ingestion/orchestrator.py` (line 94)

**Requirements**:
- Use modern Python 3.11+ syntax: `str | None` instead of `Optional[str]`
- Use built-in generics: `list[str]` instead of `List[str]`
- Always annotate return types, even for `None` → `-> None:`

**Estimated Time**: 8 hours

#### 2. Missing Docstrings
- **Requirement**: All public functions must have Google-style docstrings
- **Sections Required**: Args, Returns, Raises, Example
- **Estimated Time**: 12 hours

### Anti-Patterns to Refactor

#### 3. Global Singleton Pattern
**Current Issues**:
- `orchestrator = IngestionOrchestrator()` - Global singleton
- `graph_builder = GraphBuilder()` - Global singleton
- `embedding_generator = EmbeddingGenerator()` - Global singleton
- `llm_client = LLMClient()` - Global singleton

**Fix**: Refactor to FastAPI dependency injection pattern
**Benefits**: Easier testing, better lifecycle management
**Estimated Time**: 6 hours

#### 4. Magic Numbers
**Numbers to Extract to Configuration**:
- `0.7` - similarity thresholds (multiple files)
- `0.3` - confidence thresholds
- `1000` - chunk size defaults
- `200` - chunk overlap defaults

**Fix**: Move to `settings.py` with Field descriptions
**Estimated Time**: 3 hours

#### 5. Bare Exception Catching
**Issue**: Too many `except Exception as e:` catches
**Fix**: Replace with specific exceptions (FileNotFoundError, PermissionError, ValueError, etc.)
**Estimated Time**: 5 hours

---

## ⚡ Performance Optimizations

### Database Query Optimization

#### 1. N+1 Query Problem ✅
- **Location**: `ai_service/src/knowledge_graph/graph_builder.py:179-180`
- **Issue**: Links entities one by one instead of batch
- **Impact**: 10-100x slower for large documents
- **Fix**: Implement batch link operation with UNWIND
- **Status**: FIXED - Added `link_entities_to_chunks_batch()` and `create_relationships_batch()` methods

#### 2. Inefficient Deduplication ✅
- **Location**: `ai_service/src/retrieval/hybrid_retriever.py:289-297`
- **Issue**: O(n²) pairwise comparison
- **Impact**: 100x slower for large result sets
- **Fix**: Use hash-based deduplication (O(n))
- **Status**: FIXED - Replaced Jaccard O(n²) with MinHash/LSH O(n) algorithm

#### 3. Blocking I/O in Async Context ✅
- **Location**: `ai_service/src/services/convex_client.py:150-151`
- **Issue**: `with open()` blocks event loop
- **Fix**: Use `aiofiles` for async file I/O
- **Status**: FIXED - Added `aiofiles` dependency and converted to async file operations

---

## 🧪 Testing Infrastructure

### Unit Tests

#### 1. Parser Tests ✅
**Completed Tests**:
- `tests/test_parsers/test_pdf_parser.py` ✅
- `tests/test_parsers/test_web_parser.py` ✅
- `tests/test_parsers/test_audio_parser.py` ✅
- `tests/test_parsers/test_video_parser.py` ✅ (NEW - January 19, 2026)
- `tests/test_parsers/test_image_parser.py` ✅ (NEW - January 19, 2026)
- `tests/test_parsers/test_youtube_parser.py` ✅ (NEW - January 19, 2026)

**Coverage Goal**: >80% for all parsers
**Status**: ALL PARSER TESTS IMPLEMENTED

#### 2. API Endpoint Tests ✅ (Partial)
**Completed**:
- `tests/test_api/test_ingest_routes.py` ✅ (NEW - January 19, 2026)

**Missing**:
- `tests/test_api/test_query_routes.py`
- `tests/test_api/test_graph_routes.py`

**Estimated Time**: 8 hours remaining

#### 3. Integration Tests
**Missing**:
- End-to-end document processing tests
- RAG query integration tests
- Knowledge graph integration tests

**Estimated Time**: 20 hours

**Total Testing Time**: ~28 hours remaining (was ~48 hours)

---

## 🎨 Missing Features for Production

### Knowledge Graph

#### 1. Knowledge Graph Visualization UI
- **Status**: Backend endpoints exist, frontend component missing
- **Requirements**:
  - React force-graph component
  - Interactive node/edge clicking
  - Filter by entity type
  - Zoom/pan controls
- **Estimated Time**: 24 hours

#### 2. Entity Relationship Extraction
- **Current**: Entities extracted, relationships missing
- **Requirements**: Extract and store entity-to-entity relationships
- **Estimated Time**: 16 hours

#### 3. Graph-Based RAG Queries
- **Requirements**: Use graph traversal in retrieval
- **Estimated Time**: 8 hours

#### 4. Graph Exploration Features
- **Requirements**: 
  - Neighborhood exploration
  - Path finding between entities
  - Subgraph extraction
- **Estimated Time**: 8 hours

### User Experience

#### 5. Real-Time Job Progress Updates
- **Issue**: AI service doesn't send progress updates during processing
- **Requirements**:
  - Progress callback in orchestrator
  - WebSocket or polling for frontend
  - Progress bar with status messages
- **Estimated Time**: 8 hours

#### 6. Global Search Component
- **Requirements**:
  - Search across documents, chunks, entities, queries
  - Fulltext indexes in Neo4j
  - Debounced search input
  - Categorized results
- **Estimated Time**: 12 hours

#### 7. Document Viewer with PDF Preview
- **Requirements**:
  - Embedded PDF viewer (react-pdf)
  - Chunk highlighting
  - Page navigation
  - Sidebar with chunk list
- **Estimated Time**: 16 hours

#### 8. Complete Notifications System
- **Status**: Schema exists, UI and delivery missing
- **Requirements**:
  - Notification types (success, warning, error)
  - Notification triggers
  - Bell icon with unread count
  - Mark as read functionality
  - Email notifications (optional)
- **Estimated Time**: 12 hours

---

## 🔐 Authentication & Authorization

### API Authentication

#### 1. API Key Authentication System
**Components Needed**:
- API key generation with secure hashing
- FastAPI middleware for key verification
- Convex functions for key lookup
- Scope-based permissions
- Key rotation support

**Scopes to Implement**:
- `read:documents`
- `write:documents`
- `read:queries`
- `write:queries`
- `read:analytics`
- `admin:workspace`

**Estimated Time**: 12 hours

#### 2. User API Key Management UI
**Status**: Backend schema exists, frontend UI missing
**Requirements**:
- User can provide their own LLM API keys
- Secure encryption (AES-256-CBC)
- Key validation before storage
- Usage in query flow

**Estimated Time**: 16 hours

#### 3. Workspace Access Control
**Requirements**:
- Multi-tenant isolation
- Permission hierarchy (viewer, member, admin, owner)
- Middleware for workspace verification
- Document access control

**Estimated Time**: 10 hours

#### 4. Single Sign-On (SSO) Integration
**Options**:
- OAuth2 (Google, Microsoft)
- SAML 2.0
- JWT token handling
**Estimated Time**: 24 hours

#### 5. User Invitation System
**Requirements**:
- Email invitations
- Invitation tokens
- Role assignment on accept
- Expiration handling

**Estimated Time**: 12 hours

---

## 💳 Billing & Usage Tracking

### Usage Metering

#### 1. Usage Tracking System
**Requirements**:
- Track all billable activities
- Store in `usage` table
- Aggregate by billing period
- Resource types: documents, queries, storage, API calls

**Estimated Time**: 12 hours

#### 2. Quota Management & Enforcement
**Requirements**:
- Define pricing tiers (free, pro, enterprise)
- Implement quota checks before operations
- Return 402 Payment Required when exceeded
- Real-time usage counters

**Estimated Time**: 16 hours

#### 3. Stripe Payment Integration
**Components**:
- Create Stripe customers
- Checkout session creation
- Webhook handlers (payment success/failure)
- Subscription management
- Cancel/upgrade flows

**Estimated Time**: 24 hours

#### 4. Admin Dashboard
**Requirements**:
- Usage statistics
- Revenue metrics
- Customer list
- System health
- API rate limiting controls

**Estimated Time**: 20 hours

#### 5. Email System
**Requirements**:
- Transactional emails (welcome, invites, receipts)
- Usage warning emails (80%, 90% quota)
- Payment failure notifications
- Integration with SendGrid or Resend

**Estimated Time**: 16 hours

---

## 🚀 Production Readiness

### Monitoring & Observability

#### 1. Custom Business Metrics
**Metrics to Track**:
- Documents processed per hour
- Average processing time
- Query latency (P50, P95, P99)
- Error rates by endpoint
- LLM API usage and costs

**Estimated Time**: 8 hours

#### 2. Structured Logging
**Requirements**:
- JSON-formatted logs
- Request ID tracking
- Log aggregation (e.g., Datadog, Sentry)
- Log levels per environment

**Estimated Time**: 8 hours

#### 3. Alerting
**Alerts to Implement**:
- High error rate
- Slow query performance
- Database connection issues
- Disk space warnings
- API quota exceeded

**Estimated Time**: 8 hours

#### 4. GDPR Compliance Features
**Requirements**:
- Data export endpoint
- Right to be forgotten (data deletion)
- Consent management
- Data processing agreements
- Privacy policy

**Estimated Time**: 16 hours

#### 5. Audit Logging
**Requirements**:
- Log all data access
- Log all mutations
- User action tracking
- Compliance reporting

**Estimated Time**: 8 hours

#### 6. Data Export Functionality
**Requirements**:
- Export user data to JSON/CSV
- Export knowledge graph
- Export conversation history
- GDPR-compliant format

**Estimated Time**: 12 hours

---

## 📈 Go-to-Market (✅ COMPLETED)

### Launch Preparation

#### 1. Landing Page ✅
**Status**: Implemented (`frontend/src/components/Marketing/LandingPage.tsx`)

#### 2. Help Center ✅
**Status**: Implemented (`frontend/src/components/Support/HelpCenter.tsx`)

#### 3. Video Tutorials ✅
**Status**: Implemented (`frontend/src/components/Support/VideoTutorials.tsx`)

#### 4. Customer Support System ✅
**Status**: Implemented (`frontend/src/components/Support/CustomerSupport.tsx`)

#### 5. Load Testing & Optimization ✅
**Status**: Implemented (`tests/load/locustfile.py`)

#### 6. Deploy to Production ✅
**Status**: Implemented (`scripts/deploy.sh`, `docker-compose.prod.yml`)

---

## 📊 Summary

### Total Estimated Time

| Category | Tasks | Hours | Completed |
|----------|-------|-------|-----------|
| **Security & Data Integrity** | 3 | 4.25 | ✅ 3/3 |
| **API Contract & Compliance** | 6 | 17 | ✅ 6/6 |
| **Code Quality** | 5 | 34 | 0/5 |
| **Performance Optimizations** | 3 | 9 | ✅ 3/3 |
| **Testing Infrastructure** | 3 | 48 | 0/3 |
| **Missing Features** | 8 | 96 | 0/8 |
| **Authentication & Authorization** | 5 | 74 | 0/5 |
| **Billing & Usage Tracking** | 5 | 88 | 0/5 |
| **Production Readiness** | 6 | 52 | 0/6 |
| **Go-to-Market** | 6 | 140 | 0/6 |
| **TOTAL** | **50** | **~562 hours** | **12 completed** |

### By Priority

- **CRITICAL**: 4.25 hours
- **HIGH**: 17 hours  
- **MEDIUM**: 34 hours
- **Testing**: 48 hours
- **Features**: 96 hours
- **Auth/Billing**: 162 hours
- **Production**: 52 hours
- **Launch**: 140 hours

### Recommended Completion Order

1. **Sprint 1 (Week 1-2)**: Critical security & resource leaks (4.25h) + API compliance (17h) = 21.25h
2. **Sprint 2 (Week 3-4)**: Testing infrastructure (48h)
3. **Sprint 3 (Week 5-6)**: Code quality improvements (34h) + Performance (9h) = 43h
4. **Sprint 4 (Week 7-8)**: Knowledge graph features (56h)
5. **Sprint 5 (Week 9-10)**: User experience features (40h)
6. **Sprint 6 (Week 11-12)**: Authentication (74h)
7. **Sprint 7 (Week 13-14)**: Billing (88h)
8. **Sprint 8 (Week 15-16)**: Production readiness (52h)
9. **Sprint 9+ (Week 17+)**: Go-to-market (140h)

---

## ✅ Verification Checklist

When marking items as complete, verify:

- [ ] Code is implemented and tested
- [ ] Documentation is updated
- [ ] Tests pass (unit + integration)
- [ ] Code review completed
- [ ] No new linting errors
- [ ] Security audit passed (if applicable)
- [ ] Performance benchmarks met (if applicable)

---

**Note**: This TODO list is comprehensive and includes ALL incomplete items from the roadmap. Some items may be partially complete - check the codebase before starting work on any task.
