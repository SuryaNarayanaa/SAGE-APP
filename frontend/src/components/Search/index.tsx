import * as React from "react"
import { 
  Search, 
  FileText, 
  MessageSquare, 
  Activity, 
  ExternalLink,
  Hash,
  Database,
  Loader2
} from "lucide-react"
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { cn } from "@/lib/utils"
import { useSearch } from "@/hooks/useAPI"
import { useSearchParams, useNavigate } from "react-router-dom"

export function GlobalSearch() {
  const [searchParams, setSearchParams] = useSearchParams()
  const initialQuery = searchParams.get("q") || ""
  const [query, setQuery] = React.useState(initialQuery)
  const [filter, setFilter] = React.useState<"all" | "documents" | "entities" | "messages">("all")
  const { search, results: apiResults, isLoading } = useSearch()
  const navigate = useNavigate()

  const handleSearch = (e?: React.FormEvent) => {
    e?.preventDefault()
    if (query.trim()) {
      setSearchParams({ q: query })
      search(query)
    }
  }

  // Trigger search when query param changes
  React.useEffect(() => {
    const q = searchParams.get("q")
    if (q) {
      setQuery(q)
      search(q)
    }
  }, [searchParams, search])

  const results = {
    documents: apiResults?.results?.filter((r: any) => r.document_id || r.source === 'vector' || r.source === 'hybrid') || [],
    entities: apiResults?.results?.filter((r: any) => r.source === 'graph' || (r.type && r.type !== 'chunk' && r.type !== 'document')) || [],
    messages: [] // We don't have past queries in this API yet
  }

  // Display name helper
  const getDisplayName = (res: any) => {
    if (res.filename) return res.filename;
    if (res.metadata?.filename) return res.metadata.filename;
    if (res.label) return res.label;
    if (res.name) return res.name;
    return "Untitled Result";
  }

  // Content snippet helper
  const getContent = (res: any) => {
    return res.content || res.snippet || res.text || "";
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div className="space-y-4">
        <h2 className="text-3xl font-bold tracking-tight">Search Results</h2>
        <form onSubmit={handleSearch} className="relative">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
          <Input 
            value={query} 
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search across your knowledge base..."
            className="pl-12 h-14 text-lg bg-sidebar-accent/30 border-none ring-1 ring-border/50 shadow-xl focus-visible:ring-primary/50"
          />
          {isLoading && <Loader2 className="absolute right-4 top-1/2 -translate-y-1/2 w-5 h-5 animate-spin text-primary/50" />}
        </form>
        <div className="flex gap-2">
          {[
            { id: "all", label: "All Results", count: results.documents.length + results.entities.length },
            { id: "documents", label: "Documents", count: results.documents.length },
            { id: "entities", label: "Graph Entities", count: results.entities.length },
            { id: "messages", label: "Past Queries", count: 0 },
          ].map((f) => (
            <button
              key={f.id}
              onClick={() => setFilter(f.id as any)}
              className={cn(
                "px-4 py-1.5 rounded-full text-xs font-medium border transition-all flex items-center gap-2",
                filter === f.id ? "bg-primary text-primary-foreground border-primary" : "bg-background text-muted-foreground hover:border-primary/50"
              )}
            >
              {f.label}
              <span className={cn("opacity-50 font-mono", filter === f.id ? "text-primary-foreground" : "text-muted-foreground")}>
                {f.count}
              </span>
            </button>
          ))}
        </div>
      </div>

      <div className="space-y-8">
        {isLoading && !apiResults && (
           <div className="flex flex-col items-center justify-center py-20 gap-4">
              <Loader2 className="w-10 h-10 animate-spin text-primary/20" />
              <p className="text-sm text-muted-foreground font-mono animate-pulse">Scanning knowledge graph...</p>
           </div>
        )}

        {!isLoading && (!apiResults || apiResults.results.length === 0) && query && (
          <div className="text-center py-20 bg-muted/20 rounded-xl border border-dashed border-border/60">
             <Database className="w-12 h-12 mx-auto text-muted-foreground/30 mb-4" />
             <p className="text-sm font-medium">No results found for "{query}"</p>
             <p className="text-xs text-muted-foreground mt-1">Try different keywords or check your document processing status.</p>
          </div>
        )}

        {/* Documents Section */}
        {(filter === "all" || filter === "documents") && results.documents.length > 0 && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 text-muted-foreground px-1">
              <FileText className="w-4 h-4" />
              <h3 className="text-sm font-semibold uppercase tracking-wider">Documents</h3>
            </div>
            <div className="grid gap-3">
              {results.documents.map((doc: any, i: number) => (
                <Card 
                  key={i} 
                  className="border-none bg-sidebar-accent/20 hover:bg-sidebar-accent/40 transition-colors cursor-pointer group shadow-none"
                  onClick={() => {
                    const id = doc.document_id || doc._id || doc.id;
                    if (id) navigate(`/documents/${id}`);
                  }}
                >
                  <CardContent className="p-4 flex gap-4">
                    <div className="w-12 h-12 rounded-lg bg-background border flex items-center justify-center shrink-0 group-hover:border-primary/50 transition-colors">
                      <FileText className="w-6 h-6 text-muted-foreground" />
                    </div>
                    <div className="flex-1 min-w-0 space-y-1">
                      <div className="flex items-center justify-between">
                        <h4 className="font-bold group-hover:text-primary transition-colors">{getDisplayName(doc)}</h4>
                        <span className="text-[10px] text-muted-foreground font-mono uppercase">{doc.score ? `Score: ${doc.score.toFixed(2)}` : ""}</span>
                      </div>
                      <p className="text-sm text-muted-foreground leading-relaxed line-clamp-2">
                        {getContent(doc)}
                      </p>
                      {doc.page_number && <p className="text-[10px] text-primary/60 font-mono">PAGE {doc.page_number}</p>}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {/* Entities Section */}
        {(filter === "all" || filter === "entities") && results.entities.length > 0 && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 text-muted-foreground px-1">
              <Activity className="w-4 h-4" />
              <h3 className="text-sm font-semibold uppercase tracking-wider">Graph Knowledge</h3>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {results.entities.map((ent: any, i: number) => (
                <Card key={i} className="border-none bg-sidebar-accent/20 hover:bg-sidebar-accent/40 transition-colors cursor-pointer group shadow-none">
                   <CardContent className="p-4 flex items-center justify-between">
                      <div className="flex items-center gap-3">
                         <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center">
                            <Hash className="w-5 h-5 text-primary" />
                         </div>
                          <div>
                             <h4 className="font-bold text-sm group-hover:text-primary transition-colors">{getDisplayName(ent)}</h4>
                             <Badge variant="outline" className="text-[10px] uppercase font-mono mt-0.5">{ent.type || ent.source || 'Entity'}</Badge>
                          </div>

                      </div>
                      {ent.metadata?.score && (
                        <div className="text-right">
                           <div className="text-xs font-bold font-mono">{ent.metadata.score.toFixed(2)}</div>
                           <div className="text-[10px] text-muted-foreground uppercase">Relevance</div>
                        </div>
                      )}
                   </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {/* Messages Section - Placeholder for now */}
        {(filter === "messages") && (
          <div className="text-center py-20 text-muted-foreground">
             <MessageSquare className="w-12 h-12 mx-auto opacity-20 mb-4" />
             <p className="text-sm">Conversation history search coming soon.</p>
          </div>
        )}
      </div>

      <div className="py-12 text-center space-y-4 border-t border-dashed border-border/40">
         <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-sidebar-accent/30 text-muted-foreground">
            <Database className="w-6 h-6" />
         </div>
         <div>
            <p className="text-sm font-medium">End of results</p>
            <p className="text-xs text-muted-foreground">Didn't find what you're looking for? Try uploading more source material.</p>
         </div>
         <Button variant="outline" size="sm" className="gap-2">
            <ExternalLink className="w-4 h-4" />
            Search Web instead
         </Button>
      </div>
    </div>
  )
}
