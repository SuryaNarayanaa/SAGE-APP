/**
 * Convex Configuration for SAGE
 *
 * This file configures Convex components for the application.
 * Run `npx convex dev` to generate types after changes.
 */

import { defineApp } from "convex/server";
import rateLimiter from "@convex-dev/rate-limiter/convex.config";
import actionCache from "@convex-dev/action-cache/convex.config";
import workflow from "@convex-dev/workflow/convex.config";

// Component imports - uncomment when ready to enable
// import agent from "@convex-dev/agent/convex.config";
// import rag from "@convex-dev/rag/convex.config";
// import workpool from "@convex-dev/workpool/convex.config";

const app = defineApp();

// Rate limiting component - enabled for security
app.use(rateLimiter);

// Action cache component - enabled for caching AI service responses
app.use(actionCache);

// Workflow component - enabled for durable document processing pipelines
app.use(workflow);

// Other component registration - uncomment when ready to enable
// app.use(agent);        // AI Agent with message history and tools
// app.use(rag);          // Retrieval-Augmented Generation
// app.use(workpool);     // Task queue management

export default app;
