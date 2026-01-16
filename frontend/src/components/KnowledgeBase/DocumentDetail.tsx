import * as React from "react"
import { 
  ChevronLeft, 
  Download, 
  MoreVertical, 
  FileText, 
  Search,
  Maximize2,
  Activity,
  AlertTriangle,
  ChevronRight,
  ZoomIn,
  Loader2,
  FileSearch
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { useDocument, useDocumentGraph, useDocumentChunks } from "@/hooks/useAPI"

interface DocumentDetailProps {
  documentId: string
  onBack: () => void
}

export function DocumentDetail({ documentId, onBack }: DocumentDetailProps) {
  const [activeTab, setActiveTab] = React.useState<"viewer" | "graph">("viewer")

  const { document: apiDoc, isLoading: docLoading, error: docError } = useDocument(documentId);
  const { graphData, isLoading: graphLoading } = useDocumentGraph(documentId);
  const { chunks, isLoading: chunksLoading } = useDocumentChunks(documentId);

  const doc = React.useMemo(() => {
    if (!apiDoc) return null;
    
    // Transform API entities to UI format
    const entities = graphData?.nodes
      ?.filter((n: any) => n.type !== 'document' && n.type !== 'chunk')
      ?.map((n: any) => ({
        name: n.label,
        type: n.type,
        frequency: 1 
      })) || [];

    return {
      id: apiDoc.document_id,
      name: apiDoc.filename,
      type: apiDoc.filename.split('.').pop()?.toUpperCase() || 'FILE',
      size: apiDoc.chunk_count > 0 ? `${(apiDoc.chunk_count * 0.5).toFixed(1)} KB` : "Unknown", 
      status: apiDoc.status,
      pages: apiDoc.chunk_count || 1, 
      uploadedBy: "User",
      uploadedAt: apiDoc.created_at ? new Date(apiDoc.created_at).toLocaleDateString() : "Unknown",
      entities: entities
    };
  }, [apiDoc, graphData]);

  if (docLoading) {
    return (
      <div className="flex items-center justify-center h-full text-muted-foreground">
        <Loader2 className="w-6 h-6 animate-spin mr-2" />
        Loading document details...
      </div>
    )
  }

  if (docError || !doc) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-muted-foreground gap-4">
        <AlertTriangle className="w-8 h-8 text-destructive" />
        <p>Failed to load document: {docError || "Document not found"}</p>
        <Button onClick={onBack} variant="outline">Go Back</Button>
      </div>
    )
  }

  return (
    <div className="flex flex-col h-[calc(100vh-100px)] space-y-6 overflow-hidden">
      {/* Detail Header */}
      <div className="flex items-center justify-between border-b border-border/40 pb-4 shrink-0">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="icon" onClick={onBack} className="h-8 w-8 hover:bg-muted/50 rounded-full">
            <ChevronLeft className="w-4 h-4" />
          </Button>
          <div className="flex items-center gap-4">
            <div className="w-10 h-10 rounded-lg bg-muted/30 flex items-center justify-center border border-border/50 text-foreground/70">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-3">
                <h2 className="text-lg font-semibold tracking-tight text-foreground">{doc.name}</h2>
                <span className={cn(
                  "flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] uppercase font-medium tracking-wide font-mono",
                  doc.status === "completed" ? "bg-emerald-500/10 text-emerald-500" : 
                  doc.status === "processing" ? "bg-amber-500/10 text-amber-500" : "bg-destructive/10 text-destructive"
                )}>
                  <span className={cn(
                    "w-1.5 h-1.5 rounded-full",
                    doc.status === "completed" ? "bg-emerald-500" : 
                    doc.status === "processing" ? "bg-amber-500 animate-pulse" : "bg-destructive"
                  )} />
                  {doc.status}
                </span>
              </div>
              <p className="text-xs text-muted-foreground mt-0.5 font-mono">
                {doc.type} • {doc.size} • {doc.uploadedAt}
              </p>
            </div>
          </div>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" className="gap-2 h-8 text-xs border-border/50 font-mono">
            <Download className="w-3.5 h-3.5" />
            DOWNLOAD
          </Button>
          <Button variant="outline" size="icon" className="h-8 w-8 border-border/50">
            <MoreVertical className="w-3.5 h-3.5" />
          </Button>
        </div>
      </div>

      <div className="flex-1 flex gap-6 overflow-hidden">
        {/* Main Content Area (Viewer/Graph) */}
        <div className="flex-1 flex flex-col min-w-0 bg-card rounded-xl border border-border/40 overflow-hidden shadow-sm relative group">
          <div className="flex items-center justify-between p-2 border-b border-border/40 bg-muted/10 shrink-0">
            <div className="flex bg-muted/30 rounded-lg p-0.5 border border-border/20">
              {[
                { id: "viewer", label: "Viewer", icon: FileText },
                { id: "graph", label: "Graph View", icon: Activity },
              ].map(t => (
                <button
                  key={t.id}
                  onClick={() => setActiveTab(t.id as any)}
                  className={cn(
                    "flex items-center gap-2 px-3 py-1.5 rounded-md text-xs font-medium transition-all",
                    activeTab === t.id ? "bg-background shadow-sm text-foreground ring-1 ring-border/20" : "text-muted-foreground hover:text-foreground hover:bg-muted/50"
                  )}
                >
                  <t.icon className="w-3.5 h-3.5" />
                  {t.label}
                </button>
              ))}
            </div>
            <div className="flex items-center gap-1 pr-2">
              <Button variant="ghost" size="icon" className="w-7 h-7 text-muted-foreground hover:text-foreground">
                <Search className="w-3.5 h-3.5" />
              </Button>
              <Button variant="ghost" size="icon" className="w-7 h-7 text-muted-foreground hover:text-foreground">
                <Maximize2 className="w-3.5 h-3.5" />
              </Button>
            </div>
          </div>

          <div className="flex-1 overflow-auto bg-muted/10 flex items-start justify-center p-8 relative">
            {/* Background Pattern */}
            <div className="absolute inset-0 opacity-[0.03] pointer-events-none" style={{ backgroundImage: 'radial-gradient(circle at 1px 1px, currentColor 1px, transparent 0)', backgroundSize: '24px 24px' }} />

            {activeTab === "viewer" ? (
              <div className="w-full max-w-3xl bg-background shadow-xl border border-border/40 rounded-sm flex flex-col relative z-10 min-h-full">
                {/* Header */}
                <div className="h-12 border-b border-border/20 flex items-center px-6 bg-muted/5 shrink-0">
                    <span className="text-[10px] font-mono text-muted-foreground uppercase tracking-widest">{doc.name} - Extracted Content</span>
                </div>
                
                <div className="p-10 space-y-6">
                  {chunksLoading ? (
                    <div className="flex flex-col items-center justify-center py-20 gap-4">
                      <Loader2 className="w-8 h-8 animate-spin text-primary/40" />
                      <p className="text-sm font-mono text-muted-foreground animate-pulse">Reconstructing document layers...</p>
                    </div>
                  ) : chunks && chunks.length > 0 ? (
                    <div className="prose prose-sm dark:prose-invert max-w-none font-sans leading-relaxed text-foreground/80">
                      {chunks.map((chunk, i) => (
                        <div key={chunk.id} className="mb-8 relative group/chunk">
                          <span className="absolute -left-6 top-0 text-[9px] font-mono text-muted-foreground/40 opacity-0 group-hover/chunk:opacity-100 transition-opacity">
                            {String(i + 1).padStart(2, '0')}
                          </span>
                          <p>{chunk.content}</p>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="flex flex-col items-center justify-center py-20 text-center gap-4">
                      <div className="w-16 h-16 rounded-full bg-muted/50 flex items-center justify-center">
                        <FileSearch className="w-8 h-8 text-muted-foreground/40" />
                      </div>
                      <div>
                        <p className="text-sm font-medium">No text content available</p>
                        <p className="text-xs text-muted-foreground mt-1 max-w-[200px]">
                          {doc.status === "processing" 
                            ? "Document is still being processed. Content will appear once extraction is complete."
                            : "We couldn't extract any readable text from this document."}
                        </p>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="w-full h-full flex flex-col items-center justify-center text-muted-foreground relative z-10">
                <div className="w-20 h-20 rounded-full bg-primary/5 flex items-center justify-center mb-4 border border-primary/10 animate-pulse">
                   <Activity className="w-10 h-10 text-primary/40" />
                </div>
                <p className="text-sm font-medium font-mono uppercase tracking-widest">Graph Cortex</p>
                <p className="text-xs opacity-60 mt-1">Interactive visualization node</p>
                {graphLoading && <p className="text-[10px] mt-4 animate-pulse">Fetching neural map...</p>}
              </div>
            )}
          </div>
          
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 bg-background/90 backdrop-blur shadow-lg border border-border/40 rounded-full px-4 py-1.5 text-[10px] font-medium flex items-center gap-4 z-20">
            <span className="text-muted-foreground hover:text-foreground cursor-pointer transition-colors font-mono">
              {chunks ? `${chunks.length} Chunks` : `P. 1 / ${doc.pages}`}
            </span>
            <div className="w-px h-3 bg-border/60" />
            <span className="flex items-center gap-1.5 text-primary cursor-pointer hover:underline decoration-primary/30 underline-offset-2 font-mono">
               <ZoomIn className="w-3 h-3" />
               100%
            </span>
          </div>
        </div>

        {/* Right Sidebar (Entities/Metadata) */}
        <div className="w-80 shrink-0 flex flex-col gap-6 overflow-hidden">
          <div className="flex flex-col flex-1 border border-border/40 rounded-xl bg-card overflow-hidden">
            <div className="p-3 border-b border-border/40 flex items-center justify-between bg-muted/10">
              <h3 className="text-xs font-bold uppercase tracking-widest text-muted-foreground font-mono">Entities</h3>
              <Badge variant="outline" className="text-[10px] h-5 bg-background border-border/40 font-mono">{doc.entities.length}</Badge>
            </div>
            <div className="flex-1 overflow-y-auto p-2 space-y-1">
              {doc.entities.map((ent: { name: string; type: string; frequency?: number }, i: number) => (
                <div key={i} className="flex items-center justify-between p-2.5 rounded-lg hover:bg-muted/40 transition-all cursor-pointer group border border-transparent hover:border-border/30">
                   <div className="flex items-center gap-3 overflow-hidden">
                      <div className={cn(
                        "w-1.5 h-1.5 rounded-full shrink-0 ring-2 ring-opacity-20",
                        ent.type === "Concept" ? "bg-blue-500 ring-blue-500" : "bg-purple-500 ring-purple-500"
                      )} />
                      <div className="flex flex-col min-w-0">
                         <span className="text-xs font-medium truncate text-foreground group-hover:text-primary transition-colors">{ent.name}</span>
                         <span className="text-[9px] text-muted-foreground uppercase tracking-wider font-mono">{ent.type}</span>
                      </div>
                   </div>
                   <div className="flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                      <span className="text-[10px] text-muted-foreground font-mono bg-background/50 px-1.5 rounded">{ent.frequency}</span>
                      <ChevronRight className="w-3 h-3 text-muted-foreground" />
                   </div>
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-4">
            <div className="rounded-xl border border-border/40 bg-card p-4 space-y-3">
               <h3 className="text-xs font-bold uppercase tracking-widest text-muted-foreground mb-2 font-mono">Extraction Stats</h3>
               <div className="flex items-center justify-between text-xs">
                  <span className="text-muted-foreground">Chunks</span>
                  <span className="font-mono text-foreground">42</span>
               </div>
               <div className="w-full bg-muted/30 h-1 rounded-full overflow-hidden">
                  <div className="bg-foreground/20 h-full w-full" />
               </div>
               <div className="flex items-center justify-between text-xs pt-1">
                  <span className="text-muted-foreground">Confidence</span>
                  <span className="font-mono text-emerald-500">98.2%</span>
               </div>
               <div className="w-full bg-muted/30 h-1 rounded-full overflow-hidden">
                  <div className="bg-emerald-500 h-full w-[98%]" />
               </div>
            </div>

            <div className="p-3 rounded-lg border border-yellow-500/20 bg-yellow-500/5 flex gap-3">
               <AlertTriangle className="w-4 h-4 text-yellow-600/80 shrink-0 mt-0.5" />
               <p className="text-[10px] text-yellow-600/80 leading-relaxed font-mono">
                   WARN: 3 ambiguous relationships detected in graph extraction.
               </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
