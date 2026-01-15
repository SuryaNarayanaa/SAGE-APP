import * as React from "react"
import { 
  ChevronLeft, 
  Download, 
  Share2, 
  MoreVertical, 
  FileText, 
  Search,
  Maximize2,
  Activity,
  AlertTriangle,
  ChevronRight,
  ZoomIn
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"

interface DocumentDetailProps {
  documentId: string
  onBack: () => void
}

export function DocumentDetail({ documentId, onBack }: DocumentDetailProps) {
  const [activeTab, setActiveTab] = React.useState<"viewer" | "graph">("viewer")

  // Mock document data
  const doc = {
    id: documentId,
    name: "Q4 Finance Report.pdf",
    type: "PDF",
    size: "2.4 MB",
    status: "Completed",
    pages: 24,
    uploadedBy: "John Doe",
    uploadedAt: "Jan 14, 2026",
    entities: [
      { name: "Revenue Growth", type: "Concept", frequency: 12 },
      { name: "Operational Efficiency", type: "Concept", frequency: 8 },
      { name: "Market Expansion", type: "Concept", frequency: 5 },
      { name: "SAGE Beta", type: "Product", frequency: 3 },
      { name: "Europe", type: "Location", frequency: 2 },
    ]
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
                <span className="flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-500 text-[10px] uppercase font-medium tracking-wide font-mono">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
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

          <div className="flex-1 overflow-auto bg-muted/10 flex items-center justify-center p-8 relative">
            {/* Background Pattern */}
            <div className="absolute inset-0 opacity-[0.03] pointer-events-none" style={{ backgroundImage: 'radial-gradient(circle at 1px 1px, currentColor 1px, transparent 0)', backgroundSize: '24px 24px' }} />

            {activeTab === "viewer" ? (
              <div className="w-full max-w-3xl aspect-[1/1.414] bg-background shadow-xl border border-border/40 rounded-sm flex flex-col relative z-10">
                {/* Mock PDF Content */}
                <div className="h-16 border-b border-border/20 flex items-center px-8 bg-muted/5">
                   <div className="w-24 h-4 bg-muted/40 rounded animate-pulse" />
                </div>
                <div className="p-12 space-y-6 opacity-80">
                  <div className="h-8 w-3/4 bg-foreground/10 rounded" />
                  <div className="space-y-3 pt-4">
                    <div className="h-3 w-full bg-foreground/5 rounded" />
                    <div className="h-3 w-full bg-foreground/5 rounded" />
                    <div className="h-3 w-5/6 bg-foreground/5 rounded" />
                  </div>
                  
                  {/* Highlight Overlay Mockup */}
                  <div className="relative p-4 rounded bg-primary/5 border border-primary/20 my-6 backdrop-blur-sm">
                    <div className="absolute top-2 right-2 flex gap-1">
                       <span className="w-2 h-2 rounded-full bg-primary/40 animate-pulse" />
                    </div>
                    <div className="h-24 w-full flex items-center justify-center">
                        <span className="text-xs text-primary font-medium flex items-center gap-2 font-mono uppercase tracking-widest">
                           <Activity className="w-3 h-3" /> 
                           Analysis Active
                        </span>
                    </div>
                  </div>

                  <div className="space-y-3">
                    <div className="h-3 w-full bg-foreground/5 rounded" />
                    <div className="h-3 w-full bg-foreground/5 rounded" />
                    <div className="h-3 w-2/3 bg-foreground/5 rounded" />
                  </div>
                </div>
              </div>
            ) : (
              <div className="w-full h-full flex flex-col items-center justify-center text-muted-foreground relative z-10">
                <div className="w-20 h-20 rounded-full bg-primary/5 flex items-center justify-center mb-4 border border-primary/10 animate-pulse">
                   <Activity className="w-10 h-10 text-primary/40" />
                </div>
                <p className="text-sm font-medium font-mono uppercase tracking-widest">Graph Cortex</p>
                <p className="text-xs opacity-60 mt-1">Interactive visualization node</p>
              </div>
            )}
          </div>
          
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 bg-background/90 backdrop-blur shadow-lg border border-border/40 rounded-full px-4 py-1.5 text-[10px] font-medium flex items-center gap-4 z-20">
            <span className="text-muted-foreground hover:text-foreground cursor-pointer transition-colors font-mono">P. 1 / {doc.pages}</span>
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
              {doc.entities.map((ent, i) => (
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
