
import { useState, useEffect, useCallback } from "react";

const API_BASE_URL = "http://localhost:8000";

export function useUserDocuments(userId: string | undefined) {
  const [documents, setDocuments] = useState<any[] | undefined>(undefined);
  const [refreshCount, setRefreshCount] = useState(0);

  const refresh = useCallback(() => {
    setRefreshCount(prev => prev + 1);
  }, []);

  useEffect(() => {
    async function fetchDocuments() {
      try {
        const url = userId 
          ? `${API_BASE_URL}/ingest/documents?user_id=${userId}`
          : `${API_BASE_URL}/ingest/documents`;
        const response = await fetch(url);
        if (response.ok) {
          const data = await response.json();
          setDocuments(data);
        } else {
          console.error("Failed to fetch documents");
          setDocuments([]);
        }
      } catch (error) {
        console.error("Error fetching documents:", error);
        setDocuments([]);
      }
    }

    fetchDocuments();
  }, [userId, refreshCount]);

  return { documents, refresh };
}

export function useFileUpload() {
  const uploadFile = async (file: File, userId: string) => {
    const formData = new FormData();
    formData.append("file", file);
    
    const response = await fetch(`${API_BASE_URL}/ingest/process-file?user_id=${userId}`, {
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
    const processUrl = async (url: string, _userId: string) => {
        const response = await fetch(`${API_BASE_URL}/ingest/process-url`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url })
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

export function useDocumentProcessing() {
  // Mock hook to maintain compatibility
  const processDocument = async (_documentId: string, _type: string) => {
    return { success: true };
  }
  return { processDocument };
}

export function useDocument(documentId: string | undefined) {
  const [document, setDocument] = useState<any | undefined>(undefined);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchDocument() {
      if (!documentId) return;
      
      setIsLoading(true);
      setError(null);
      
      try {
        const response = await fetch(`${API_BASE_URL}/ingest/status/${documentId}`);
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
  }, [documentId]);

  return { document, isLoading, error };
}

export function useDocumentGraph(documentId: string | undefined) {
  const [graphData, setGraphData] = useState<any | undefined>(undefined);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchGraph() {
      if (!documentId) return;
      
      setIsLoading(true);
      setError(null);
      
      try {
        const response = await fetch(`${API_BASE_URL}/graph/document/${documentId}?include_chunks=false&include_entities=true&max_nodes=100`);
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
  }, [documentId]);

  return { graphData, isLoading, error };
}

export function useDocumentChunks(documentId: string | undefined) {
  const [chunks, setChunks] = useState<any[] | undefined>(undefined);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchChunks() {
      if (!documentId) return;
      
      setIsLoading(true);
      setError(null);
      
      try {
        const response = await fetch(`${API_BASE_URL}/ingest/document/${documentId}/chunks`);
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
  }, [documentId]);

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
