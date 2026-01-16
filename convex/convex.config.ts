/**
 * Convex Configuration for SAGE
 * 
 * NOTE: Component integration is currently disabled pending proper setup.
 * To enable components:
 * 1. Run `npx convex dev` to generate types
 * 2. Uncomment the component imports and app.use() calls
 * 3. Set required environment variables (OPENAI_API_KEY, etc.)
 */

import { defineApp } from "convex/server";

// Component imports - uncomment when ready to enable
// import agent from "@convex-dev/agent/convex.config";
// import rag from "@convex-dev/rag/convex.config";
// import rateLimiter from "@convex-dev/rate-limiter/convex.config";
// import workflow from "@convex-dev/workflow/convex.config";
// import actionCache from "@convex-dev/action-cache/convex.config";
// import workpool from "@convex-dev/workpool/convex.config";

const app = defineApp();

// Component registration - uncomment when ready to enable
// app.use(agent);        // AI Agent with message history and tools
// app.use(rag);          // Retrieval-Augmented Generation
// app.use(rateLimiter);  // Rate limiting
// app.use(workflow);     // Durable workflows
// app.use(actionCache);  // Action response caching
// app.use(workpool);     // Task queue management

export default app;
