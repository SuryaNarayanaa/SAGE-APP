# SAGE - TODO List

> **Last Updated**: January 19, 2026 (Comprehensive Audit Completed)
> 
> This document contains ALL incomplete items from the comprehensive roadmap.
> Tasks are organized by priority and category.
> 
> **Audit Summary**: Many items previously marked incomplete are now verified as COMPLETED.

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

#### 3. Global Singleton Pattern ✅
**Status**: FIXED - Refactored to FastAPI dependency injection pattern
- `ai_service/src/api/dependencies.py` - Centralized dependency management
- `init_dependencies()` - Initializes clients in lifespan
- `get_convex_client()`, `get_neo4j_client()`, `get_orchestrator()`, `get_graph_builder()`, `get_embedding_generator()` - FastAPI Depends() functions

**Benefits Achieved**: Easier testing, better lifecycle management

#### 4. Magic Numbers ✅
**Status**: FIXED - All extracted to `settings.py` with Field descriptions
- `similarity_threshold: float = 0.7`
- `entity_confidence_threshold: float = 0.3`
- `chunk_size: int = 1000`
- `chunk_overlap: int = 200`
- And more: `chunk_similarity_threshold`, `rerank_score_threshold`, etc.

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

#### 2. API Endpoint Tests ✅
**Completed**:
- `tests/test_api/test_ingest_routes.py` ✅ (NEW - January 19, 2026)
- `tests/test_api/test_query_routes.py` ✅ (NEW - January 19, 2026)
- `tests/test_api/test_graph_routes.py` ✅ (NEW - January 19, 2026)

**Missing**:
- None

**Estimated Time**: Completed

#### 3. Integration Tests
**Status**: PARTIALLY IMPLEMENTED
**Existing**:
- `tests/test_integration/test_document_processing.py` ✅

**Missing**:
- RAG query integration tests
- Knowledge graph integration tests
- More end-to-end document processing coverage

**Estimated Time**: 16 hours remaining

**Total Testing Time**: ~28 hours remaining (was ~48 hours)

---

## 🎨 Missing Features for Production

### Knowledge Graph

#### 1. Knowledge Graph Visualization UI ✅
- **Status**: IMPLEMENTED (January 19, 2026)
- **Components Created**:
  - `frontend/src/components/KnowledgeGraph/GraphVisualization.tsx` - Interactive force-graph
  - `frontend/src/components/KnowledgeGraph/index.tsx` - Component exports
- **Features**:
  - Interactive force-directed graph using `react-force-graph-2d`
  - Color-coded entity types (Person, Organization, Location, etc.)
  - Zoom/pan controls, fit-to-screen, search
  - Toggle chunks/entities visibility
  - Node click for details, hover highlighting
  - Legend and stats panels
- **Backend API**: Already exists at `/graph/document/{id}`, `/graph/full`, `/graph/search`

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

#### 5. Real-Time Job Progress Updates ✅
- **Issue**: AI service doesn't send progress updates during processing
- **Requirements**:
  - Progress callback in orchestrator
  - WebSocket or polling for frontend
  - Progress bar with status messages
- **Estimated Time**: 8 hours
- **Status**: IMPLEMENTED (January 19, 2026)
  - Added `updateJobProgress` internal mutation in `convex/internal.ts`
  - Added `/webhook/progress` HTTP route in `convex/http.ts` with HMAC verification
  - Added `update_job_progress()` method in `ai_service/src/services/convex_client.py`
  - Added progress callbacks in `/api/process` endpoint in `ai_service/src/api/routes/ingest.py`
  - Created `ProcessingProgress` React component in `frontend/src/components/KnowledgeBase/ProcessingProgress.tsx`
  - Integrated progress display into KnowledgeBase document table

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

#### 8. Complete Notifications System ✅
- **Status**: IMPLEMENTED (January 19, 2026)
- **Components Created**:
  - `convex/notifications.ts` - Full notification functions (create, list, mark read, delete, cleanup)
  - `frontend/src/components/Notifications/NotificationBell.tsx` - Bell icon with dropdown
  - `frontend/src/components/Notifications/index.tsx` - Component exports
- **Features**:
  - Notification types: document_processed, document_failed, quota_warning, invitation_accepted, etc.
  - Bell icon with unread count badge
  - Dropdown with notification list
  - Mark as read (single/all), delete, clear read
  - Color-coded notification types
  - Time-ago formatting
  - Real-time updates via Convex reactive queries
- **Internal Mutations**: `onDocumentProcessed`, `onQuotaWarning`, `cleanupOldNotifications`

---

## 🔐 Authentication & Authorization

### API Authentication

#### 1. API Key Authentication System ✅
**Status**: FULLY IMPLEMENTED (January 18-19, 2026)

**Implementation**:
- `ai_service/src/auth/api_keys.py` - Key generation with SHA-256 hashing
- `ai_service/src/auth/models.py` - UserContext and scope models
- `ai_service/src/middleware/auth.py` - FastAPI middleware for key verification
- `convex/apiKeys.ts` - Full CRUD operations for API keys

**Features**:
- SHA-256 hashing with constant-time comparison
- Indexed key lookups by prefix for performance
- Scope-based permissions (read:documents, write:documents, admin:*, etc.)
- Optional key expiration
- `verify_api_key()`, `require_scope()`, `require_any_scope()`, `optional_auth()` dependencies

#### 2. User API Key Management UI ✅
**Status**: FULLY IMPLEMENTED
- `frontend/src/components/Settings/APIKeySettings.tsx` - Full UI for creating, viewing, revoking API keys with scope selection

#### 3. Workspace Access Control ✅
**Status**: FULLY IMPLEMENTED
- `ai_service/src/middleware/workspace.py` - Multi-tenant isolation
- Permission hierarchy (viewer, member, admin, owner)
- `verify_workspace_access()`, `verify_document_access()`, `require_workspace_permission()` dependencies
- `convex/workspaces.ts` - Full workspace management

#### 4. Single Sign-On (SSO) Integration
**Status**: NOT IMPLEMENTED
**Options**:
- OAuth2 (Google, Microsoft)
- SAML 2.0
- JWT token handling
**Estimated Time**: 24 hours

#### 5. User Invitation System ✅
**Status**: FULLY IMPLEMENTED (January 18, 2026)
- `convex/invitations.ts` - Complete invitation workflow
  - `sendInvitation()` - Send invites with role
  - `acceptInvitation()` - Accept with token
  - `declineInvitation()` - Decline invite
  - `revokeInvitation()` - Revoke pending
  - `resendInvitation()` - Resend with new token
- `frontend/src/components/Settings/TeamSettings.tsx` - Team management UI
- `convex/workspaces.ts` - Team member management
  - `updateMemberRole()`, `removeMember()`, `transferOwnership()`, `leaveWorkspace()`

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

#### 1. Custom Business Metrics ✅
**Metrics to Track**:
- Documents processed per hour
- Average processing time
- Query latency (P50, P95, P99)
- Error rates by endpoint
- LLM API usage and costs

**Status**: IMPLEMENTED (January 19, 2026)
- Added `ai_service/src/config/metrics.py` with Prometheus metrics
- Metrics: documents processed, query latency, LLM usage, API requests, cache operations
- Includes decorators: `@track_document_processing`, `@track_query`, `@track_llm_request`
- Global `MetricsCollector` class for easy metric recording

**Estimated Time**: 8 hours

#### 2. Structured Logging ✅
**Requirements**:
- JSON-formatted logs
- Request ID tracking
- Log aggregation (e.g., Datadog, Sentry)
- Log levels per environment

**Status**: IMPLEMENTED (January 19, 2026)
- Added `ai_service/src/config/logging.py` with JSON formatter
- Request ID context tracking via context vars
- `LogEvents` class for structured event logging
- Automatic sensitive data redaction

**Estimated Time**: 8 hours

#### 3. Alerting ✅
**Alerts to Implement**:
- High error rate
- Slow query performance
- Database connection issues
- Disk space warnings
- API quota exceeded

**Status**: IMPLEMENTED (January 19, 2026)
- Added `ai_service/src/config/alerting.py` with AlertManager
- 15 predefined alert rules for common issues
- Webhook integration (Slack, Discord, PagerDuty)
- Alert cooldown and rate limiting

**Estimated Time**: 8 hours

#### 4. GDPR Compliance Features ✅
**Requirements**:
- Data export endpoint
- Right to be forgotten (data deletion)
- Consent management
- Data processing agreements
- Privacy policy

**Status**: IMPLEMENTED (January 19, 2026)
- Added `ai_service/src/api/routes/gdpr.py` with full GDPR endpoints
- Data export: POST /gdpr/export (JSON/CSV format)
- Data deletion: POST /gdpr/delete (Right to Erasure)
- Consent management: POST/GET/DELETE /gdpr/consent
- Data access log: GET /gdpr/access-log (Subject Access Request)

**Estimated Time**: 16 hours

#### 5. Audit Logging ✅
**Requirements**:
- Log all data access
- Log all mutations
- User action tracking
- Compliance reporting

**Status**: IMPLEMENTED (January 19, 2026)
- Added `AuditLogMiddleware` in `ai_service/src/middleware/observability.py`
- Tracks sensitive operations (POST, PUT, DELETE on key endpoints)
- Logs user ID, workspace ID, client IP, user agent
- Integrates with Convex `activityLog` table

**Estimated Time**: 8 hours

#### 6. Data Export Functionality ✅
**Requirements**:
- Export user data to JSON/CSV
- Export knowledge graph
- Export conversation history
- GDPR-compliant format

**Status**: IMPLEMENTED (January 19, 2026)
- Background task for async export generation
- ZIP file with JSON/CSV data
- Includes README with export metadata
- 7-day expiration for download links

**Estimated Time**: 12 hours

---

## 📈 Go-to-Market (✅ ALL COMPLETED)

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
| **Code Quality** | 5 | 34 | ✅ 2/5 |
| **Performance Optimizations** | 3 | 9 | ✅ 3/3 |
| **Testing Infrastructure** | 3 | 48 | ⚡ 1/3 (partial) |
| **Missing Features** | 8 | 96 | ✅ 3/8 |
| **Authentication & Authorization** | 5 | 74 | ✅ 4/5 |
| **Billing & Usage Tracking** | 5 | 88 | 0/5 |
| **Production Readiness** | 6 | 52 | ✅ 6/6 |
| **Go-to-Market** | 6 | 140 | ✅ 6/6 |
| **TOTAL** | **50** | **~562 hours** | **34+ completed** |

### By Priority

- **CRITICAL**: 4.25 hours ✅ DONE
- **HIGH**: 17 hours ✅ DONE
- **MEDIUM**: ~20 hours remaining (type hints, docstrings, bare exceptions)
- **Testing**: ~16 hours remaining
- **Features**: ~50 hours remaining (global search, document viewer, entity relationships)
- **Auth/Billing**: 112 hours (SSO + all billing)
- **Production**: ✅ DONE

### Recommended Completion Order (Updated)

1. **Sprint 1 (Complete)**: Critical security & API compliance ✅
2. **Sprint 2 (Complete)**: Knowledge Graph Visualization ✅, Notifications ✅
3. **Sprint 3 (Current)**: Remaining code quality (type hints, docstrings) + integration tests
4. **Sprint 4**: Global search + document viewer
5. **Sprint 5**: Usage tracking + quota enforcement
6. **Sprint 6**: Stripe integration + SSO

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
