
import { useState, useEffect } from "react";

const API_BASE_URL = "http://localhost:8000";

export function useUserDocuments(userId: string | undefined) {
  const [documents, setDocuments] = useState<any[] | undefined>(undefined);

  useEffect(() => {
    async function fetchDocuments() {
      try {
        const response = await fetch(`${API_BASE_URL}/ingest/documents`);
        if (response.ok) {
          const data = await response.json();
          // Map API response to expected frontend format if needed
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

    if (userId) {
      fetchDocuments();
    } else {
        // Fetch anyway for demo
        fetchDocuments();
    }
  }, [userId]);

  return documents;
}

export function useFileUpload() {
  const uploadFile = async (file: File, _userId: string) => {
    const formData = new FormData();
    formData.append("file", file);
    
    const response = await fetch(`${API_BASE_URL}/ingest/process-file`, {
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
