import { useState, useEffect } from "react"
import { 
  FileText, 
  Search, 
  Filter, 
  Download, 
  MoreVertical,
  ExternalLink,
  CheckCircle2,
  Clock,
  Plus,
  AlertCircle,
  Trash2
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { cn } from "@/lib/utils"
import { CreateDocumentModal } from "./CreateDocumentModal"
import { ProcessingProgress } from "./ProcessingProgress"
import { EmptyState, ErrorState, TableSkeleton } from "@/components/ui/states"
import { useDocumentProcessing } from "@/hooks/useAPI"

/**
 * REFACTORED KNOWLEDGE BASE COMPONENT
 * STABLE VERSION: 2026-01-15 17:31
 */

interface KnowledgeBaseProps {
  onSelectDoc: (id: string) => void
  documentsData?: any[]
  isLoading?: boolean
  error?: string | null
  onRefresh?: () => void
}

export function KnowledgeBase({ 
  onSelectDoc,
  documentsData,
  isLoading: externalLoading,
  error: externalError,
  onRefresh
}: KnowledgeBaseProps) {
  
  const [localDocs, setLocalDocs] = useState<any[] | null>(null)
  
  // Sync local docs with external data
  useEffect(() => {
    if (documentsData) {
      setLocalDocs(documentsData)
    }
  }, [documentsData])

  const isLoading = externalLoading ?? false
  const error = externalError ?? null
  const { deleteDocument, deleteDocumentsBatch } = useDocumentProcessing()
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [isDeleting, setIsDeleting] = useState(false)

  const toggleSelect = (e: React.MouseEvent, id: string) => {
    e.stopPropagation()
    setSelectedIds(prev => 
      prev.includes(id) ? prev.filter(i => i !== id) : [...prev, id]
    )
  }

  const toggleSelectAll = () => {
    if (selectedIds.length === (displayDocs?.length || 0)) {
      setSelectedIds([])
    } else {
      setSelectedIds(displayDocs?.map(d => d._id) || [])
    }
  }

  const handleDelete = async (e: React.MouseEvent, docId: string) => {
    e.stopPropagation()
    if (window.confirm("Are you sure you want to delete this document? This will remove all associated graph data.")) {
      // Optimistic update
      if (localDocs) {
        setLocalDocs(prev => prev ? prev.filter(d => d._id !== docId) : null)
      }
      
      setIsDeleting(true)
      const result = await deleteDocument(docId)
      setIsDeleting(false)
      
      if (result.success) {
        setSelectedIds(prev => prev.filter(id => id !== docId))
        onRefresh?.()
      } else {
        alert("Failed to delete document")
        // Rollback if needed
        if (documentsData) setLocalDocs(documentsData)
      }
    }
  }

  const handleBatchDelete = async () => {
    if (selectedIds.length === 0) return
    if (window.confirm(`Are you sure you want to delete ${selectedIds.length} documents? This will remove all associated graph data.`)) {
      // Optimistic update
      const idsToDelete = [...selectedIds]
      if (localDocs) {
        setLocalDocs(prev => prev ? prev.filter(d => !idsToDelete.includes(d._id)) : null)
      }
      
      setIsDeleting(true)
      const result = await deleteDocumentsBatch(idsToDelete)
      setIsDeleting(false)
      
      if (result.success) {
        setSelectedIds([])
        onRefresh?.()
      } else {
        alert("Failed to delete documents")
        if (documentsData) setLocalDocs(documentsData)
      }
    }
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "completed": return <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
      case "processing": return <Clock className="w-3.5 h-3.5 text-amber-500 animate-pulse" />
      case "failed": return <AlertCircle className="w-3.5 h-3.5 text-destructive" />
      default: return null
    }
  }

  const formatSize = (bytes: number) => {
    if (!bytes || bytes === 0) return "0 B";
    const k = 1024;
    const sizes = ["B", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + " " + sizes[i];
  }

  const formatDate = (timestamp: number) => {
    if (!timestamp) return "Jan 01, 2026";
    return new Date(timestamp).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric"
    })
  }

  const displayDocs = localDocs || documentsData || []

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-light tracking-tight text-foreground">Knowledge Base</h2>
          <p className="text-muted-foreground font-light text-sm">Manage your source documents and monitor extraction status.</p>
        </div>
        <div className="flex gap-2">
          {selectedIds.length > 0 && (
            <Button 
              variant="destructive" 
              size="sm" 
              className="gap-2 h-8 text-xs font-mono"
              onClick={handleBatchDelete}
            >
              <Trash2 className="w-3.5 h-3.5" />
              DELETE SELECTED ({selectedIds.length})
            </Button>
          )}

          <Button variant="outline" size="sm" className="gap-2 h-8 text-xs border-border/60 font-mono">
            <Download className="w-3.5 h-3.5" />
            EXPORT
          </Button>
          
          <CreateDocumentModal onSuccess={onRefresh}>
            <Button size="sm" className="gap-2 h-8 text-xs bg-primary text-primary-foreground hover:bg-primary/90 font-mono tracking-wider">
              <Plus className="w-3.5 h-3.5" />
              UPLOAD
            </Button>
          </CreateDocumentModal>
        </div>
      </div>

      <div className="border border-border/40 rounded-xl overflow-hidden bg-card/50 backdrop-blur-sm min-h-[400px] flex flex-col">
        <div className="p-4 border-b border-border/40 flex flex-col sm:flex-row sm:items-center gap-4">
          <div className="relative flex-1 max-w-md">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-muted-foreground" />
            <Input 
              placeholder="Filter documents..." 
              className="pl-9 h-8 bg-background border-border/40 text-xs focus-visible:ring-1 focus-visible:ring-primary/20 font-mono" 
            />
          </div>
          <div className="flex gap-2 ml-auto">
            <Button variant="outline" size="sm" className="h-8 text-xs border-border/40 gap-2 font-normal text-muted-foreground hover:text-foreground">
              <Filter className="w-3.5 h-3.5" />
              Filter
            </Button>
            <Button variant="outline" size="sm" className="h-8 text-xs border-border/40 font-normal text-muted-foreground hover:text-foreground">
              Status: All
            </Button>
          </div>
        </div>

        {isLoading ? (
          <TableSkeleton rows={5} />
        ) : error ? (
          <div className="flex-1 flex items-center justify-center">
            <ErrorState error={error} retryAction={() => window.location.reload()} />
          </div>
        ) : displayDocs.length === 0 ? (
          <div className="flex-1 flex items-center justify-center">
            <EmptyState 
              title="No documents found" 
              description="Upload your first document to get started." 
              action={
                <CreateDocumentModal onSuccess={onRefresh}>
                  <Button variant="outline" className="mt-4">Upload Document</Button>
                </CreateDocumentModal>
              }
            />
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-muted/30 text-muted-foreground text-[10px] uppercase tracking-wider font-medium font-mono">
                  <tr>
                    <th className="py-3 px-4 w-10">
                      <input 
                        type="checkbox" 
                        className="rounded border-border/50 bg-background"
                        checked={selectedIds.length > 0 && selectedIds.length === (displayDocs?.length || 0)}
                        onChange={toggleSelectAll}
                      />
                    </th>
                    <th className="py-3 px-4 font-medium">Name</th>
                    <th className="py-3 px-4 font-medium w-32">Status</th>
                    <th className="py-3 px-4 font-medium w-24 hidden md:table-cell">Size</th>
                    <th className="py-3 px-4 font-medium w-32 hidden lg:table-cell">Added</th>
                    <th className="py-3 px-4 font-medium w-16 text-right"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/30">
                  {displayDocs.map((doc: any) => (
                    <tr 
                      key={doc._id} 
                      className={cn(
                        "group hover:bg-muted/40 transition-colors cursor-pointer",
                        selectedIds.includes(doc._id) && "bg-primary/5 hover:bg-primary/10"
                      )}
                      onClick={() => onSelectDoc(doc._id)}
                    >
                      <td className="py-3 px-4" onClick={(e) => e.stopPropagation()}>
                        <input 
                          type="checkbox" 
                          className="rounded border-border/50 bg-background"
                          checked={selectedIds.includes(doc._id)}
                          onChange={(e) => toggleSelect(e as any, doc._id)}
                        />
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded bg-background border border-border/50 flex items-center justify-center text-muted-foreground group-hover:text-foreground group-hover:border-primary/30 transition-all">
                            <FileText className="w-4 h-4" />
                          </div>
                          <div className="min-w-0">
                            <p className="font-medium text-foreground truncate max-w-[200px] sm:max-w-xs text-sm">{doc.filename}</p>
                            <p className="text-[10px] text-muted-foreground font-mono">{doc.fileType?.toUpperCase()}</p>
                          </div>
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex flex-col gap-1">
                          <div className="flex items-center gap-2">
                            {getStatusIcon(doc.status)}
                            <span className={cn(
                              "text-xs font-medium",
                              doc.status === "completed" ? "text-foreground" : "text-muted-foreground"
                            )}>{doc.status}</span>
                          </div>
                          {/* Show progress bar for processing documents */}
                          {doc.status === "processing" && (
                            <ProcessingProgress 
                              documentId={doc._id} 
                              compact 
                              className="mt-1"
                            />
                          )}
                        </div>
                      </td>
                      <td className="py-3 px-4 hidden md:table-cell">
                        <Badge variant="secondary" className="bg-muted/50 text-muted-foreground font-mono text-[10px] h-5 border-0">
                          {formatSize(doc.metadata?.size)}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 text-xs text-muted-foreground hidden lg:table-cell font-mono">
                        {formatDate(doc.uploadedAt)}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <div className="flex justify-end gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                          <Button variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-foreground">
                            <ExternalLink className="w-3.5 h-3.5" />
                          </Button>
                          <DropdownMenu>
                            <DropdownMenuTrigger asChild>
                              <Button variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-foreground">
                                <MoreVertical className="w-3.5 h-3.5" />
                              </Button>
                            </DropdownMenuTrigger>
                             <DropdownMenuContent align="end" className="w-40">
                               <DropdownMenuItem>View Graph</DropdownMenuItem>
                               <DropdownMenuItem>Download</DropdownMenuItem>
                               <DropdownMenuItem 
                                 className="text-destructive focus:text-destructive"
                                 onClick={(e) => handleDelete(e, doc._id)}
                               >
                                 Delete
                               </DropdownMenuItem>
                             </DropdownMenuContent>

                          </DropdownMenu>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            
            <div className="p-4 border-t border-border/40 flex items-center justify-between text-xs text-muted-foreground mt-auto">
              <span className="font-mono">Showing {displayDocs.length} documents</span>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" className="h-7 text-xs px-2 border-border/40" disabled>Previous</Button>
                <Button variant="outline" size="sm" className="h-7 text-xs px-2 border-border/40">Next</Button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
