/**
 * Convex Agent Hooks for SAGE
 * React hooks for interacting with the SAGE AI Agent
 * 
 * NOTE: These hooks require Convex to be configured and running.
 * The API types will be generated when you run `npx convex dev`.
 * If Convex is not configured, use the direct API hooks in useAPI.ts instead.
 */

// Note: Convex hooks would be used when full Convex integration is enabled
// import { useAction, useMutation } from "convex/react";
import { useState, useCallback, useEffect } from "react";

// ============================================================================
// TYPE DEFINITIONS
// ============================================================================

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt: number;
  toolCalls?: Array<{
    name: string;
    args: unknown;
  }>;
}

export interface UseSageAgentOptions {
  userId: string;
  documentIds?: string[];
  onError?: (error: Error) => void;
  /** User's OpenRouter API key for using their own credits */
  openRouterKey?: string;
  /** User's preferred model (e.g., "deepseek/deepseek-r1-0528:free") */
  preferredModel?: string;
}

export interface RateLimitStatus {
  aiQueries: { allowed: boolean; retryAt?: number };
  uploads: { allowed: boolean; retryAt?: number };
}

// ============================================================================
// AGENT CHAT HOOKS
// ============================================================================

/**
 * Hook for managing SAGE agent chat sessions
 * 
 * Usage:
 * ```tsx
 * const { messages, sendMessage, isLoading } = useSageAgent({ userId: "user123" });
 * 
 * // Send a message
 * await sendMessage("What is the summary of my documents?");
 * ```
 */
export function useSageAgent(options: UseSageAgentOptions) {
  const [threadId, setThreadId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isConvexAvailable, setIsConvexAvailable] = useState(false);

  // Try to dynamically import Convex API
  useEffect(() => {
    import("../../../convex/_generated/api")
      .then(() => setIsConvexAvailable(true))
      .catch(() => {
        console.info("Convex API not available. Agent features disabled.");
        setIsConvexAvailable(false);
      });
  }, []);

  /**
   * Start a new conversation thread
   */
  const createThread = useCallback(async (initialMessage?: string) => {
    if (!isConvexAvailable) {
      setError("Convex agent not available. Please use the direct API.");
      return null;
    }

    setIsLoading(true);
    setError(null);

    try {
      // Dynamic import of Convex API (currently unused, for future integration)
      // const { api } = await import("../../../convex/_generated/api");
      
      // Build request body with optional user OpenRouter preferences
      const requestBody: Record<string, unknown> = {
        question: initialMessage,
        use_web_search: true,
      };
      
      // Add user's OpenRouter API key if provided
      if (options.openRouterKey) {
        requestBody.user_openrouter_key = options.openRouterKey;
      }
      
      // Add user's preferred model if provided
      if (options.preferredModel) {
        requestBody.user_model = options.preferredModel;
      }
      
      // This would need to be called via useAction, but we're showing the pattern
      const response = await fetch("http://localhost:8000/query/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(requestBody),
      });

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();
      
      const newThreadId = `thread_${Date.now()}`;
      setThreadId(newThreadId);

      if (initialMessage) {
        setMessages([
          {
            id: `user-${Date.now()}`,
            role: "user",
            content: initialMessage,
            createdAt: Date.now(),
          },
          {
            id: `assistant-${Date.now()}`,
            role: "assistant",
            content: result.answer,
            createdAt: Date.now(),
          },
        ]);
      }

      return newThreadId;
    } catch (err) {
      const error = err instanceof Error ? err : new Error(String(err));
      setError(error.message);
      options.onError?.(error);
      throw error;
    } finally {
      setIsLoading(false);
    }
  }, [isConvexAvailable, options]);

  /**
   * Send a message to the agent
   */
  const sendMessage = useCallback(async (message: string, documentIds?: string[]) => {
    setIsLoading(true);
    setError(null);

    // Add user message immediately
    setMessages((prev) => [
      ...prev,
      {
        id: `user-${Date.now()}`,
        role: "user",
        content: message,
        createdAt: Date.now(),
      },
    ]);

    try {
      // Build request body with optional user OpenRouter preferences
      const requestBody: Record<string, unknown> = {
        question: message,
        use_web_search: true,
        max_contexts: 10,
        document_ids: documentIds || options.documentIds,
      };
      
      // Add user's OpenRouter API key if provided
      if (options.openRouterKey) {
        requestBody.user_openrouter_key = options.openRouterKey;
      }
      
      // Add user's preferred model if provided
      if (options.preferredModel) {
        requestBody.user_model = options.preferredModel;
      }

      // Use direct API call as fallback
      const response = await fetch("http://localhost:8000/query/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(requestBody),
      });

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();

      // Add assistant response
      setMessages((prev) => [
        ...prev,
        {
          id: `assistant-${Date.now()}`,
          role: "assistant",
          content: result.answer,
          createdAt: Date.now(),
        },
      ]);

      return result;
    } catch (err) {
      const error = err instanceof Error ? err : new Error(String(err));
      setError(error.message);
      options.onError?.(error);

      // Add error message
      setMessages((prev) => [
        ...prev,
        {
          id: `error-${Date.now()}`,
          role: "assistant",
          content: `Error: ${error.message}`,
          createdAt: Date.now(),
        },
      ]);

      throw error;
    } finally {
      setIsLoading(false);
    }
  }, [options]);

  /**
   * Clear the current conversation
   */
  const clearConversation = useCallback(() => {
    setThreadId(null);
    setMessages([]);
    setError(null);
  }, []);

  return {
    threadId,
    messages,
    isLoading,
    error,
    isConvexAvailable,
    sendMessage,
    createThread,
    clearConversation,
  };
}

// ============================================================================
// RATE LIMIT HOOKS
// ============================================================================

/**
 * Hook to check rate limits
 * Falls back to allowing all requests if Convex is not configured
 */
export function useRateLimits(_userId?: string | null) {
  const [rateLimitStatus, setRateLimitStatus] = useState<RateLimitStatus>({
    aiQueries: { allowed: true },
    uploads: { allowed: true },
  });

  const checkLimits = useCallback(async () => {
    // If Convex is not configured, allow all requests
    // In production, this would check the actual rate limits
    setRateLimitStatus({
      aiQueries: { allowed: true },
      uploads: { allowed: true },
    });
  }, []);

  const consumeAI = useCallback(async () => {
    // Placeholder - would consume rate limit token
    return true;
  }, []);

  const consumeUpload = useCallback(async () => {
    // Placeholder - would consume rate limit token
    return true;
  }, []);

  return {
    rateLimitStatus,
    checkLimits,
    consumeAI,
    consumeUpload,
  };
}

// ============================================================================
// WORKFLOW HOOKS
// ============================================================================

/**
 * Hook for document processing workflows
 * Uses direct API calls when Convex workflows are not available
 */
export function useDocumentWorkflow() {
  const [workflowId, setWorkflowId] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);

  const startDocumentProcessing = useCallback(async (
    documentId: string,
    userId: string,
    _options?: {
      skipEmbedding?: boolean;
      skipEntityExtraction?: boolean;
      skipGraphBuilding?: boolean;
    }
  ) => {
    setIsProcessing(true);
    setStatus("started");

    try {
      // Use direct API call
      const response = await fetch(`http://localhost:8000/ingest/process`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: documentId,
          user_id: userId,
        }),
      });

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();
      setWorkflowId(result.job_id || `workflow_${Date.now()}`);
      setStatus("processing");

      return {
        workflowId: result.job_id,
        documentId,
        message: "Processing started",
      };
    } catch (error) {
      setStatus("failed");
      throw error;
    }
  }, []);

  const pollStatus = useCallback(async () => {
    if (!workflowId) return null;

    try {
      const response = await fetch(`http://localhost:8000/ingest/status/${workflowId}`);
      
      if (!response.ok) {
        return { status: "unknown" };
      }

      const result = await response.json();
      setStatus(result.status);
      
      if (result.status === "completed" || result.status === "failed") {
        setIsProcessing(false);
      }
      
      return result;
    } catch (error) {
      console.error("Error polling workflow status:", error);
      return null;
    }
  }, [workflowId]);

  const cancel = useCallback(async () => {
    setIsProcessing(false);
    setStatus("cancelled");
  }, []);

  return {
    workflowId,
    status,
    isProcessing,
    startDocumentProcessing,
    pollStatus,
    cancel,
  };
}

// ============================================================================
// CACHED DATA HOOKS
// ============================================================================

/**
 * Hook for cached workspace stats
 * Uses direct API with client-side caching when Convex is not available
 */
export function useCachedWorkspaceStats() {
  const [stats, setStats] = useState<unknown>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [fromCache, setFromCache] = useState(false);

  const refresh = useCallback(async () => {
    setIsLoading(true);
    try {
      // Check local cache first
      const cached = sessionStorage.getItem("workspace_stats");
      const cacheTime = sessionStorage.getItem("workspace_stats_time");
      
      if (cached && cacheTime) {
        const age = Date.now() - parseInt(cacheTime);
        if (age < 2 * 60 * 1000) { // 2 minute cache
          setStats(JSON.parse(cached));
          setFromCache(true);
          setIsLoading(false);
          return;
        }
      }

      const response = await fetch("http://localhost:8000/workspace/stats");
      
      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();
      
      // Cache the result
      sessionStorage.setItem("workspace_stats", JSON.stringify(result));
      sessionStorage.setItem("workspace_stats_time", Date.now().toString());
      
      setStats(result);
      setFromCache(false);
    } catch (error) {
      console.error("Error fetching stats:", error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { stats, isLoading, fromCache, refresh };
}

/**
 * Hook for cached document summary
 */
export function useCachedDocumentSummary(documentId: string | undefined) {
  const [summary, setSummary] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [fromCache, setFromCache] = useState(false);

  const generate = useCallback(async () => {
    if (!documentId) return;

    setIsLoading(true);
    
    // Check local cache
    const cacheKey = `summary_${documentId}`;
    const cached = sessionStorage.getItem(cacheKey);
    
    if (cached) {
      setSummary(cached);
      setFromCache(true);
      setIsLoading(false);
      return;
    }

    try {
      const response = await fetch("http://localhost:8000/query/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: "Provide a comprehensive summary of this document.",
          document_ids: [documentId],
          use_web_search: false,
        }),
      });

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();
      
      // Cache the result
      sessionStorage.setItem(cacheKey, result.answer);
      
      setSummary(result.answer);
      setFromCache(false);
    } catch (error) {
      console.error("Error generating summary:", error);
    } finally {
      setIsLoading(false);
    }
  }, [documentId]);

  return { summary, isLoading, fromCache, generate };
}

/**
 * Hook for cached search
 */
export function useCachedSearch() {
  const [results, setResults] = useState<unknown>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [fromCache, setFromCache] = useState(false);

  const search = useCallback(async (query: string, options?: {
    searchType?: string;
    topK?: number;
  }) => {
    setIsLoading(true);
    
    // Simple cache key
    const cacheKey = `search_${query}_${options?.searchType || "hybrid"}_${options?.topK || 10}`;
    const cached = sessionStorage.getItem(cacheKey);
    const cacheTime = sessionStorage.getItem(`${cacheKey}_time`);
    
    if (cached && cacheTime) {
      const age = Date.now() - parseInt(cacheTime);
      if (age < 30 * 60 * 1000) { // 30 minute cache
        const result = JSON.parse(cached);
        setResults(result);
        setFromCache(true);
        setIsLoading(false);
        return result;
      }
    }

    try {
      const response = await fetch("http://localhost:8000/query/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query,
          search_type: options?.searchType || "hybrid",
          top_k: options?.topK || 10,
        }),
      });

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();
      
      // Cache the result
      sessionStorage.setItem(cacheKey, JSON.stringify(result));
      sessionStorage.setItem(`${cacheKey}_time`, Date.now().toString());
      
      setResults(result);
      setFromCache(false);
      return result;
    } catch (error) {
      console.error("Error searching:", error);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, []);

  return { results, isLoading, fromCache, search };
}
