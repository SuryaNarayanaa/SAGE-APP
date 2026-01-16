/**
 * Custom hooks for Convex data fetching and mutations
 * These hooks provide type-safe access to Convex backend
 * 
 * NOTE: These hooks are ONLY used when Convex is configured (VITE_CONVEX_URL is set).
 * The AI Service (localhost:8000) is the primary backend for document processing,
 * embeddings, and RAG queries. Convex is optional and used for:
 * - Real-time document sync across clients
 * - User preferences and session storage
 * - File upload storage
 * 
 * If Convex is not configured, the app falls back to direct AI Service API calls
 * via the useAPI.ts hooks.
 */

import { useQuery, useMutation, useAction } from "convex/react";
import { api } from "../../../convex/_generated/api";
import type { Id } from "../../../convex/_generated/dataModel";

// ============================================================================
// USER HOOKS
// ============================================================================

/**
 * Hook to get or create a user for Convex database sync.
 * 
 * IMPORTANT: This is for Convex database operations only.
 * The AI Service backend does not require authentication - it accepts
 * any user_id for document association.
 * 
 * The getOrCreateDemoUser helper is for development mode when you want
 * to quickly test Convex features without setting up full auth.
 * In production, integrate with Clerk or another auth provider.
 */
export function useCurrentUser() {
  const upsertUser = useMutation(api.users.upsertUser);
  
  return {
    upsertUser,
    /**
     * Create/get a development user for testing Convex features.
     * This creates a local session in Convex - not related to AI Service auth.
     */
    async getOrCreateDemoUser(email?: string, name?: string) {
      const userId = await upsertUser({
        email: email ?? `dev_${Date.now()}@sage.local`,
        name: name ?? "Development User",
      });
      return userId;
    }
  };
}

// ============================================================================
// DOCUMENT HOOKS
// ============================================================================

/**
 * Hook to fetch documents for a user
 */
export function useUserDocuments(userId: Id<"users"> | undefined) {
  return useQuery(
    api.documents.getUserDocuments,
    userId ? { userId } : "skip"
  );
}

/**
 * Hook to fetch a single document
 */
export function useDocument(documentId: Id<"documents"> | undefined) {
  return useQuery(
    api.documents.getDocument,
    documentId ? { documentId } : "skip"
  );
}

/**
 * Hook to fetch document with chunks
 */
export function useDocumentWithChunks(documentId: Id<"documents"> | undefined) {
  return useQuery(
    api.documents.getDocumentWithChunks,
    documentId ? { documentId } : "skip"
  );
}

/**
 * Hook for document mutations
 */
export function useDocumentMutations() {
  const uploadDocument = useMutation(api.documents.uploadDocument);
  const updateStatus = useMutation(api.documents.updateStatus);
  const deleteDocument = useMutation(api.documents.deleteDocument);
  
  return {
    uploadDocument,
    updateStatus,
    deleteDocument,
  };
}

// ============================================================================
// STORAGE HOOKS
// ============================================================================

/**
 * Hook for file upload to Convex storage
 */
export function useFileUpload() {
  const generateUploadUrl = useMutation(api.storage.generateUploadUrl);
  const saveFileAfterUpload = useMutation(api.storage.saveFileAfterUpload);
  
  return {
    generateUploadUrl,
    saveFileAfterUpload,
    
    /**
     * Upload a file to Convex storage
     */
    async uploadFile(
      file: File,
      userId: Id<"users">,
      workspaceId?: Id<"workspaces">
    ) {
      // Generate upload URL
      const uploadUrl = await generateUploadUrl();
      
      // Upload file to storage
      const response = await fetch(uploadUrl, {
        method: "POST",
        headers: { "Content-Type": file.type },
        body: file,
      });
      
      if (!response.ok) {
        throw new Error("Failed to upload file");
      }
      
      const { storageId } = await response.json();
      
      // Determine file type
      const extension = file.name.split(".").pop()?.toLowerCase() || "";
      const fileType = getFileType(extension);
      
      // Save document record
      const documentId = await saveFileAfterUpload({
        storageId,
        filename: file.name,
        fileType,
        userId,
        workspaceId,
        metadata: {
          size: file.size,
          mimeType: file.type,
        },
      });
      
      return { documentId, storageId };
    }
  };
}

function getFileType(extension: string): string {
  const typeMap: Record<string, string> = {
    pdf: "pdf",
    doc: "docx",
    docx: "docx",
    txt: "text",
    md: "text",
    png: "image",
    jpg: "image",
    jpeg: "image",
    gif: "image",
    webp: "image",
    mp3: "audio",
    wav: "audio",
    m4a: "audio",
    mp4: "video",
    webm: "video",
    mov: "video",
    csv: "csv",
    xlsx: "xlsx",
    xls: "xlsx",
  };
  return typeMap[extension] || "unknown";
}

// ============================================================================
// QUERY HOOKS
// ============================================================================

/**
 * Hook for user queries/chat history
 */
export function useUserQueries(userId: Id<"users"> | undefined, limit?: number) {
  return useQuery(
    api.queries.getUserQueries,
    userId ? { userId, limit } : "skip"
  );
}

/**
 * Hook for query with citations
 */
export function useQueryWithCitations(queryId: Id<"queries"> | undefined) {
  return useQuery(
    api.queries.getQueryWithCitations,
    queryId ? { queryId } : "skip"
  );
}

/**
 * Hook for AI query action
 */
export function useAIQuery() {
  const queryAI = useAction(api.actions.queryAI);
  
  return {
    queryAI,
    async askQuestion(
      userId: string,
      question: string,
      documentIds?: Id<"documents">[]
    ) {
      return await queryAI({
        userId,
        question,
        documentIds,
      });
    }
  };
}

// ============================================================================
// PROCESSING HOOKS
// ============================================================================

/**
 * Hook to trigger document processing
 */
export function useDocumentProcessing() {
  const triggerProcessing = useAction(api.actions.triggerDocumentProcessing);
  const checkHealth = useAction(api.actions.checkAIServiceHealth);
  
  return {
    triggerProcessing,
    checkHealth,
    
    async processDocument(documentId: Id<"documents">, processingType?: string) {
      return await triggerProcessing({ documentId, processingType });
    },
    
    async checkAIServiceHealth() {
      return await checkHealth({});
    }
  };
}

// ============================================================================
// ANALYTICS HOOKS
// ============================================================================

/**
 * Hook for workspace statistics
 */
export function useWorkspaceStats(workspaceId: Id<"workspaces"> | undefined) {
  return useQuery(
    api.users.getWorkspaceStats,
    workspaceId ? { workspaceId } : "skip"
  );
}

/**
 * Hook for storage usage
 */
export function useStorageUsage(userId: Id<"users"> | undefined) {
  return useQuery(
    api.storage.getUserStorageUsage,
    userId ? { userId } : "skip"
  );
}

// ============================================================================
// ENTITIES HOOKS
// ============================================================================

/**
 * Hook for document entities
 */
export function useDocumentEntities(documentId: Id<"documents"> | undefined) {
  return useQuery(
    api.entities.getDocumentEntities,
    documentId ? { documentId } : "skip"
  );
}
