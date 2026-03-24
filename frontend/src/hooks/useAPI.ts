
import { useState, useEffect, useCallback, useRef } from "react";
import { getAIServiceUrl } from "@/lib/config";

const API_BASE_URL = getAIServiceUrl();

// ============ WORKSPACE STATS ============

export interface WorkspaceStats {
  documents: {
    total: number;
    by_status: Record<string, number>;
    by_type: Record<string, number>;
  };
  entities: {
    total: number;
    by_type: Record<string, number>;
  };
  chunks: {
    total: number;
  };
  queries: {
    total: number;
  };
  relationships: {
    total: number;
  };
}

export function useWorkspaceStats(userId?: string) {
  const [stats, setStats] = useState<WorkspaceStats | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const url = userId 
        ? `${API_BASE_URL}/workspace/stats?user_id=${userId}`
        : `${API_BASE_URL}/workspace/stats`;
      const response = await fetch(url);
      if (response.ok) {
        const data = await response.json();
        setStats(data);
      } else {
        setError("Failed to fetch workspace stats");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch stats");
    } finally {
      setIsLoading(false);
    }
  }, [userId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { stats, isLoading, error, refresh };
}

// ============ ASK SAGE (RAG Query) ============

export interface Citation {
  index: number;
  source_type: string;
  snippet: string;
  document_id?: string;
  chunk_id?: string;
  page_number?: number;
  timestamp_start?: number;
  timestamp_end?: number;
  url?: string;
  source_score?: number;
  rerank_score?: number;
  source_title?: string;
  support_span?: string;
}

export interface QueryResponse {
  question: string;
  answer: string;
  citations: Citation[];
  confidence: number;
  web_answer?: string;
  answer_mode?: string;
  grounded?: boolean;
}

export function useAskSage() {
  const [response, setResponse] = useState<QueryResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const ask = async (
    question: string,
    options: {
      document_ids?: string[];
      use_web_search?: boolean;
      max_contexts?: number;
      strict_grounding?: boolean;
      /** User's preferred model (e.g., "deepseek/deepseek-r1-0528:free") */
      user_model?: string;
    } = {}
  ): Promise<QueryResponse | null> => {
    setIsLoading(true);
    setError(null);
    setResponse(null);

    try {
      const requestBody: Record<string, unknown> = {
        question,
        document_ids: options.document_ids,
        use_web_search: options.use_web_search ?? true,
        max_contexts: options.max_contexts ?? 10,
        strict_grounding: options.strict_grounding ?? false,
      };
      
      if (options.user_model) {
        requestBody.user_model = options.user_model;
      }

      const response = await fetch(`${API_BASE_URL}/query/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(requestBody),
      });

      if (response.ok) {
        const data = await response.json();
        setResponse(data);
        return data;
      } else {
        const errorText = await response.text();
        setError(errorText || "Query failed");
        return null;
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Query failed");
      return null;
    } finally {
      setIsLoading(false);
    }
  };

  const askStream = async (
    question: string,
    onChunk: (text: string) => void,
    options: {
      document_ids?: string[];
      use_web_search?: boolean;
      max_contexts?: number;
      strict_grounding?: boolean;
    } = {}
  ): Promise<void> => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await fetch(`${API_BASE_URL}/query/ask-stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          document_ids: options.document_ids,
          use_web_search: options.use_web_search ?? true,
          max_contexts: options.max_contexts ?? 10,
          strict_grounding: options.strict_grounding ?? false,
          stream: true,
        }),
      });

      if (!response.ok) {
        throw new Error("Stream request failed");
      }

      const reader = response.body?.getReader();
      if (!reader) throw new Error("No response body");

      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const data = line.slice(6);
            if (data === "[DONE]") {
              break;
            }
            try {
              const parsed = JSON.parse(data);
              if (parsed.text) {
                onChunk(parsed.text);
              }
              if (parsed.error) {
                setError(parsed.error);
              }
            } catch {
              // Skip non-JSON lines
            }
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Streaming failed");
    } finally {
      setIsLoading(false);
    }
  };

  const clear = () => {
    setResponse(null);
    setError(null);
  };

  return { ask, askStream, response, isLoading, error, clear };
}

// ============ DOCUMENT OPERATIONS ============

export function useUserDocuments(userId: string | undefined) {
  const [documents, setDocuments] = useState<any[] | undefined>(undefined);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refreshCount, setRefreshCount] = useState(0);
  
  // Use a ref to always have the latest value in the effect without dependencies
  const documentsRef = useRef<any[] | undefined>(undefined);
  useEffect(() => {
    documentsRef.current = documents;
  }, [documents]);

  const refresh = useCallback(() => {
    setRefreshCount(prev => prev + 1);
  }, []);

  useEffect(() => {
    let isMounted = true;

    async function fetchDocuments() {
      // If we already have documents, don't show skeleton again, just update in background
      if (documentsRef.current === undefined) {
        setIsLoading(true);
      }
      
      try {
        const url = userId 
          ? `${API_BASE_URL}/api/documents?user_id=${userId}`
          : `${API_BASE_URL}/api/documents`;
        
        const response = await fetch(url);
        if (response.ok) {
          const data = await response.json();
          if (isMounted) {
            setDocuments(data);
            setError(null);
          }
        } else {
          const text = await response.text();
          console.error("Failed to fetch documents:", text);
          // Don't clear existing documents on refresh failure
          if (isMounted) {
            setError("Failed to fetch documents");
          }
        }
      } catch (error) {
        console.error("Error fetching documents:", error);
        if (isMounted) {
          setError(error instanceof Error ? error.message : "Connection error");
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    }

    fetchDocuments();
    return () => { isMounted = false; };
  }, [userId, refreshCount]);

  return { documents, isLoading, error, refresh };
}

export function useFileUpload() {
  const uploadFile = async (file: File, userId: string) => {
    const formData = new FormData();
    formData.append("file", file);
    
    const response = await fetch(`${API_BASE_URL}/api/process-file?user_id=${userId}`, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`Failed to upload file: ${errorText}`);
    }

    const result = await response.json();
    return { documentId: result.document_id };
  };

  return { uploadFile };
}

export function useUrlProcessing() {
    const processUrl = async (url: string, userId?: string) => {
        const response = await fetch(`${API_BASE_URL}/api/process-url`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, user_id: userId })
        });
        
        if (!response.ok) {
            const errorText = await response.text();
            throw new Error(`Failed to process URL: ${errorText}`);
        }
        
        const result = await response.json();
        return { documentId: result.document_id };
    }
    return { processUrl };
}

export function useDocumentProcessing(userId?: string) {
  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const processDocument = async (documentId: string, _type: string) => {
    setIsProcessing(true);
    setError(null);
    try {
      // Trigger reprocessing via the API if needed
      const response = await fetch(`${API_BASE_URL}/api/status/${documentId}?user_id=${encodeURIComponent(userId ?? "")}`);
      if (response.ok) {
        return { success: true };
      } else {
        setError("Failed to check document status");
        return { success: false };
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Processing failed");
      return { success: false };
    } finally {
      setIsProcessing(false);
    }
  };

  const deleteDocument = async (documentId: string) => {
    setIsProcessing(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/api/document/${documentId}?user_id=${encodeURIComponent(userId ?? "")}`, {
        method: "DELETE",
      });
      if (response.ok) {
        return { success: true };
      } else {
        const text = await response.text();
        setError(text || "Delete failed");
        return { success: false };
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
      return { success: false };
    } finally {
      setIsProcessing(false);
    }
  };

  const deleteDocumentsBatch = async (documentIds: string[]) => {
    setIsProcessing(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/api/documents/batch-delete?user_id=${encodeURIComponent(userId ?? "")}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ document_ids: documentIds }),
      });
      if (response.ok) {
        return { success: true };
      } else {
        const text = await response.text();
        setError(text || "Batch delete failed");
        return { success: false };
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Batch delete failed");
      return { success: false };
    } finally {
      setIsProcessing(false);
    }
  };

  return { processDocument, deleteDocument, deleteDocumentsBatch, isProcessing, error };
}

export function useDocument(documentId: string | undefined, userId?: string) {
  const [document, setDocument] = useState<any | undefined>(undefined);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchDocument() {
      if (!documentId) return;
      
      setIsLoading(true);
      setError(null);
      
      try {
        const response = await fetch(`${API_BASE_URL}/api/status/${documentId}?user_id=${encodeURIComponent(userId ?? "")}`);
        if (response.ok) {
          const data = await response.json();
          setDocument(data);
        } else {
          setError("Failed to fetch document details");
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "An error occurred");
      } finally {
        setIsLoading(false);
      }
    }

    if (documentId) {
      fetchDocument();
    }
  }, [documentId, userId]);

  return { document, isLoading, error };
}

export function useDocumentGraph(documentId: string | undefined, userId?: string) {
  const [graphData, setGraphData] = useState<any | undefined>(undefined);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchGraph() {
      if (!documentId) return;
      
      setIsLoading(true);
      setError(null);
      
      try {
        const response = await fetch(`${API_BASE_URL}/graph/document/${documentId}?include_chunks=false&include_entities=true&max_nodes=100&user_id=${encodeURIComponent(userId ?? "")}`);
        if (response.ok) {
          const data = await response.json();
          setGraphData(data);
        } else {
          setError("Failed to fetch graph data");
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "An error occurred");
      } finally {
        setIsLoading(false);
      }
    }

    if (documentId) {
      fetchGraph();
    }
  }, [documentId, userId]);

  return { graphData, isLoading, error };
}

export function useDocumentChunks(documentId: string | undefined, userId?: string) {
  const [chunks, setChunks] = useState<any[] | undefined>(undefined);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchChunks() {
      if (!documentId) return;
      
      setIsLoading(true);
      setError(null);
      
      try {
        const response = await fetch(`${API_BASE_URL}/api/document/${documentId}/chunks?user_id=${encodeURIComponent(userId ?? "")}`);
        if (response.ok) {
          const data = await response.json();
          setChunks(data);
        } else {
          setError("Failed to fetch document content");
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "An error occurred");
      } finally {
        setIsLoading(false);
      }
    }

    if (documentId) {
      fetchChunks();
    }
  }, [documentId, userId]);

  return { chunks, isLoading, error };
}

export function useSearch() {
  const [results, setResults] = useState<any>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const search = async (query: string, options: { search_type?: string, top_k?: number } = {}) => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/query/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ 
          query, 
          search_type: options.search_type || "hybrid",
          top_k: options.top_k || 10
        })
      });
      if (response.ok) {
        const data = await response.json();
        setResults(data);
        return data;
      } else {
        const errText = await response.text();
        setError(errText);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setIsLoading(false);
    }
  };

  return { search, results, isLoading, error };
}

// ============ GRAPH API HOOKS ============

export interface GraphNode {
  id: string;
  label: string;
  type: string;
  size: number;
  color?: string;
  metadata?: Record<string, any>;
}

export interface GraphLink {
  source: string;
  target: string;
  label: string;
  weight: number;
}

export interface GraphData {
  nodes: GraphNode[];
  links: GraphLink[];
  stats: Record<string, any>;
}

export interface GraphStats {
  total_nodes: number;
  total_relationships: number;
  node_counts: Record<string, number>;
  relationship_counts: Record<string, number>;
}

export function useGraphStats() {
  const [stats, setStats] = useState<GraphStats | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/graph/stats`);
      if (response.ok) {
        const data = await response.json();
        setStats(data);
      } else {
        setError("Failed to fetch graph stats");
        setStats(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch stats");
      setStats(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { stats, isLoading, error, refresh };
}

export function useGraphSearch() {
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const searchGraph = async (
    query: string, 
    entityTypes?: string[], 
    maxNodes: number = 30
  ) => {
    setIsLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ query, max_nodes: maxNodes.toString() });
      if (entityTypes && entityTypes.length > 0) {
        entityTypes.forEach(t => params.append('entity_types', t));
      }
      
      const response = await fetch(`${API_BASE_URL}/graph/search?${params}`);
      if (response.ok) {
        const data = await response.json();
        setGraphData(data);
        return data;
      } else {
        setError("Search failed");
        return null;
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
      return null;
    } finally {
      setIsLoading(false);
    }
  };

  return { searchGraph, graphData, isLoading, error };
}

export function useFullGraph(maxNodes: number = 200) {
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/graph/full?max_nodes=${maxNodes}`);
      if (response.ok) {
        const data = await response.json();
        setGraphData(data);
      } else {
        // Fallback: if full endpoint doesn't exist, try stats
        const statsResponse = await fetch(`${API_BASE_URL}/graph/stats`);
        if (statsResponse.ok) {
          // Return empty graph with stats
          setGraphData({ nodes: [], links: [], stats: await statsResponse.json() });
        } else {
          setError("Failed to fetch graph data");
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch graph");
    } finally {
      setIsLoading(false);
    }
  }, [maxNodes]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { graphData, isLoading, error, refresh };
}

export function useEntityGraph(entityId: string | undefined, depth: number = 2) {
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchEntityGraph() {
      if (!entityId) return;
      
      setIsLoading(true);
      setError(null);
      
      try {
        const response = await fetch(
          `${API_BASE_URL}/graph/entity/${entityId}?depth=${depth}&max_nodes=50`
        );
        if (response.ok) {
          const data = await response.json();
          setGraphData(data);
        } else {
          setError("Failed to fetch entity graph");
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "An error occurred");
      } finally {
        setIsLoading(false);
      }
    }

    if (entityId) {
      fetchEntityGraph();
    }
  }, [entityId, depth]);

  return { graphData, isLoading, error };
}

// ============ LLM CONFIGURATION ============

export interface LLMProviderStatus {
  openrouter: { available: boolean; model: string };
  gemini: { available: boolean; model: string };
  ollama: { available: boolean; model: string; host: string };
  primary: string | null;
}

export interface OpenRouterModel {
  id: string;
  name: string;
  description?: string;
  context_length?: number;
  pricing?: {
    prompt: string;
    completion: string;
  };
}

export function useLLMStatus() {
  const [status, setStatus] = useState<LLMProviderStatus | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/llm/status`);
      if (response.ok) {
        const data = await response.json();
        setStatus(data);
      } else {
        setError("Failed to fetch LLM status");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch status");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { status, isLoading, error, refresh };
}

export function useOpenRouterModels() {
  const [popularModels, setPopularModels] = useState<OpenRouterModel[]>([]);
  const [allModels, setAllModels] = useState<OpenRouterModel[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const fetchPopularModels = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/llm/models/popular`);
      if (response.ok) {
        const data = await response.json();
        if (data && Array.isArray(data.models)) {
          setPopularModels(data.models);
        } else {
          console.error("Unexpected response format from popular models API:", data);
          setPopularModels([]);
        }
      }
    } catch (err) {
      console.error("Failed to fetch popular models:", err);
    }
  }, []);

  const fetchAllModels = useCallback(async (apiKey?: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/llm/models/all`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(apiKey ? { apiKey } : {}),
      });
      if (response.ok) {
        const data = await response.json();
        if (data.error) {
          setError(data.error);
        } else {
          setAllModels(data.models || []);
        }
      } else {
        setError("Failed to fetch models");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch models");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchPopularModels();
  }, [fetchPopularModels]);

  return { popularModels, allModels, fetchAllModels, isLoading, error };
}

/**
 * Hook to fetch all FREE OpenRouter models
 * Queries the /llm/models/free endpoint which returns only models with $0 pricing
 */
export function useFreeOpenRouterModels() {
  const [freeModels, setFreeModels] = useState<OpenRouterModel[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const fetchFreeModels = useCallback(async (apiKey?: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/llm/models/free`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(apiKey ? { apiKey } : {}),
      });
      if (response.ok) {
        const data = await response.json();
        if (data.error) {
          setError(data.error);
          setFreeModels([]);
        } else {
          setFreeModels(data.models || []);
        }
      } else {
        setError("Failed to fetch free models");
        setFreeModels([]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch free models");
      setFreeModels([]);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const clearModels = useCallback(() => {
    setFreeModels([]);
    setError(null);
  }, []);

  return { freeModels, fetchFreeModels, clearModels, isLoading, error };
}

export function useValidateOpenRouterKey() {
  const [isValidating, setIsValidating] = useState<boolean>(false);
  const [validationResult, setValidationResult] = useState<{
    valid: boolean;
    error?: string;
    model_count?: number;
  } | null>(null);

  const validateKey = async (apiKey: string) => {
    setIsValidating(true);
    setValidationResult(null);
    try {
      const response = await fetch(`${API_BASE_URL}/llm/validate-key`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: apiKey }),
      });
      if (response.ok) {
        const data = await response.json();
        // Ensure error is a string if present
        if (data.error && typeof data.error !== 'string') {
          data.error = JSON.stringify(data.error);
        }
        setValidationResult(data);
        return data;
      } else {
        const result = { valid: false, error: "Validation request failed" };
        setValidationResult(result);
        return result;
      }
    } catch (err) {
      const result = { valid: false, error: err instanceof Error ? err.message : "Validation failed" };
      setValidationResult(result);
      return result;
    } finally {
      setIsValidating(false);
    }
  };

  return { validateKey, isValidating, validationResult };
}

export function useTestGeneration() {
  const [isTesting, setIsTesting] = useState<boolean>(false);
  const [testResult, setTestResult] = useState<{
    success: boolean;
    response?: string;
    model?: string;
    error?: string;
  } | null>(null);

  const testGeneration = async (apiKey: string, model: string, prompt?: string) => {
    setIsTesting(true);
    setTestResult(null);
    try {
      const response = await fetch(`${API_BASE_URL}/llm/test-generation`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ 
          api_key: apiKey, 
          model, 
          prompt: prompt || "Say hello in one sentence." 
        }),
      });
      if (response.ok) {
        const data = await response.json();
        // Ensure error is a string if present
        if (data.error && typeof data.error !== 'string') {
          data.error = JSON.stringify(data.error);
        }
        setTestResult(data);
        return data;
      } else {
        const result = { success: false, error: "Test request failed" };
        setTestResult(result);
        return result;
      }
    } catch (err) {
      const result = { success: false, error: err instanceof Error ? err.message : "Test failed" };
      setTestResult(result);
      return result;
    } finally {
      setIsTesting(false);
    }
  };

  return { testGeneration, isTesting, testResult };
}

// ============ USER OPENROUTER KEY HOOK ============

/**
 * Legacy hook kept for compatibility; stored API keys are no longer returned to the browser.
 */
export function useUserOpenRouterKey(userId: string | undefined) {
  const [model, setModel] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchKey() {
      if (!userId) {
        setIsLoading(false);
        return;
      }

      try {
        // Try to dynamically import Convex and fetch model preferences only
        const { api } = await import("../../../convex/_generated/api");
        const { ConvexHttpClient } = await import("convex/browser");
        
        // Create a Convex HTTP client for one-off queries
        const convexUrl = import.meta.env.VITE_CONVEX_URL;
        if (!convexUrl) {
          throw new Error("VITE_CONVEX_URL is not configured");
        }
        const client = new ConvexHttpClient(convexUrl);
        
        const result = await client.query(api.users.getUserLLMPreferences, { userId });
        
        if (result?.openrouterModel) {
          setModel(result.openrouterModel);
        }
      } catch (err) {
        // Convex not available or query failed - this is expected in some cases
        console.debug("Could not fetch OpenRouter key from Convex:", err);
        setError(err instanceof Error ? err.message : "Failed to fetch key");
      } finally {
        setIsLoading(false);
      }
    }

    fetchKey();
  }, [userId]);

  return { apiKey: null, model, isLoading, error };
}
