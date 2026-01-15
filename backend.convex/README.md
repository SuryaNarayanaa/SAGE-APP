# SAGE Convex Backend

This is the Convex backend for the SAGE (Strategic AI for Goal Driven Enterprises) multimodal Graph RAG system.

## Overview

The Convex backend handles:
- Real-time data synchronization
- File storage management
- Document, chunk, entity, and citation management
- Job tracking for async operations
- HTTP webhooks for Python AI service integration
- Query management and result tracking

## Project Structure

```
convex/
├── _generated/         # Auto-generated Convex types
├── schema.ts          # Database schema definition
├── documents.ts       # Document management (mutations & queries)
├── chunks.ts          # Chunk operations
├── entities.ts        # Entity operations
├── citations.ts       # Citation management
├── jobs.ts            # Job tracking
├── queries.ts         # Query management
├── actions.ts         # Actions for calling Python AI service
├── http.ts            # HTTP endpoints and webhooks
└── helpers.ts         # Utility functions
```

## Database Schema

### Tables

1. **documents** - Stores metadata about uploaded files
   - Indexes: `by_user`, `by_status`, `by_user_and_status`

2. **chunks** - Text chunks extracted from documents
   - Indexes: `by_document`, `by_document_and_index`

3. **entities** - Extracted entities (PERSON, ORG, etc.)
   - Indexes: `by_document`, `by_name`, `by_type`, `by_name_and_type`

4. **citations** - References and citations for answers
   - Indexes: `by_query`, `by_document`, `by_chunk`

5. **jobs** - Async processing job tracking
   - Indexes: `by_document`, `by_status`, `by_type`, `by_document_and_type`

6. **queries** - User queries and their results
   - Indexes: `by_user`, `by_status`, `by_user_and_status`

## Installation

To install dependencies:

```bash
npm install
```

## Development

Run the Convex dev server:

```bash
npx convex dev
```

Deploy to production:

```bash
npx convex deploy
```

## Environment Variables

Set these in your Convex dashboard:

- `AI_SERVICE_URL` - URL of the Python AI service (default: http://localhost:8000)

## API Documentation

See the full API documentation in the [docs](./docs/API.md) or explore the functions in the Convex dashboard.

### Key Functions

**Documents:**
- `uploadDocument`, `deleteDocument`, `getUserDocuments`, `getDocumentWithChunks`

**Chunks:**
- `createChunks`, `getDocumentChunks`, `getChunkContext`

**Entities:**
- `createEntities`, `getDocumentEntities`, `searchEntities`

**Citations:**
- `createCitations`, `getQueryCitations`

**Jobs:**
- `createJob`, `updateJobStatus`, `getDocumentProcessingStatus`

**Actions:**
- `triggerDocumentProcessing`, `queryAI`, `checkAIServiceHealth`

### HTTP Endpoints

All endpoints are exposed at `https://<deployment-name>.convex.site`

- `POST /webhook/processing-complete` - Receive processing results
- `POST /webhook/job-status` - Receive job updates
- `GET /health` - Health check
- `GET /files/url` - Get file download URL

## Testing

Test mutations and queries in the Convex dashboard or CLI:

```bash
npx convex run documents:getUserDocuments '{"userId": "user123"}'
```

## Integration with Python AI Service

Processing Flow:
1. User uploads file → `uploadDocument`
2. Trigger `triggerDocumentProcessing` action
3. Action calls Python `/api/process`
4. Python processes and calls `/webhook/processing-complete`
5. Webhook stores chunks/entities
6. Status updated to "completed"

## License

MIT
