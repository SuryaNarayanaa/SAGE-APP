/**
 * Convex Component Configuration for SAGE
 * Defines all components used in the SAGE AI Service
 */

import { defineApp } from "convex/server";
import agent from "@convex-dev/agent/convex.config";
import rag from "@convex-dev/rag/convex.config";
import rateLimiter from "@convex-dev/rate-limiter/convex.config";
import workflow from "@convex-dev/workflow/convex.config";
import actionCache from "@convex-dev/action-cache/convex.config";
import workpool from "@convex-dev/workpool/convex.config";

const app = defineApp();

// AI Agent Component - For intelligent chat with message history and tools
app.use(agent);

// RAG Component - Retrieval-Augmented Generation for document search
app.use(rag);

// Rate Limiter Component - Protect API from abuse
app.use(rateLimiter);

// Workflow Component - Durable multi-step document processing
app.use(workflow);

// Action Cache Component - Cache expensive AI responses
app.use(actionCache);

// Workpool Component - Queue management for async tasks
app.use(workpool);

export default app;
