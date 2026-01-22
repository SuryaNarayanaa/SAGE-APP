import * as React from "react"
import { 
  Search, 
  FileText, 
  MessageSquare, 
  Activity, 
  ExternalLink,
  Hash,
  Database,
  Loader2,
  Clock,
  X,
  ChevronRight
} from "lucide-react"
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { cn } from "@/lib/utils"
import { useSearch } from "@/hooks/useAPI"
import { useNavigate, useSearchParams } from "react-router-dom"
import { useQuery } from "convex/react"
import { api } from "../../../../convex/_generated/api"
import { useAuth } from "@/providers/AuthProvider"

// Debounce hook for search input
function useDebounce<T>(value: T, delay: number): T {
  const [debouncedValue, setDebouncedValue] = React.useState<T>(value)

  React.useEffect(() => {
    const timer = setTimeout(() => setDebouncedValue(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])

  return debouncedValue
}

type SearchFilter = "all" | "documents" | "entities" | "chunks" | "queries"

interface SearchResult {
  type: "document" | "entity" | "chunk" | "query"
  id: string
  title: string
  preview: string
  timestamp?: number
  score?: number
  metadata?: Record<string, any>
}

export function GlobalSearch() {
  const [searchParams, setSearchParams] = useSearchParams()
  const initialQuery = searchParams.get("q") || ""
  const [query, setQuery] = React.useState(initialQuery)
  const [filter, setFilter] = React.useState<SearchFilter>("all")
  const [isSearching, setIsSearching] = React.useState(false)
  const { search, results: apiResults, isLoading: apiLoading } = useSearch()
  const navigate = useNavigate()
  const inputRef = React.useRef<HTMLInputElement>(null)
  const { user } = useAuth()
  
  // Debounce search query for smoother UX
  const debouncedQuery = useDebounce(query, 300)

  // Convex search for local data (documents, entities, chunks, queries)
  const convexResults = useQuery(
    api.search.globalSearch,
    user?.convexId && debouncedQuery.length >= 2
      ? { 
          query: debouncedQuery, 
          userId: user.convexId,
          contentTypes: filter === "all" 
            ? ["documents", "chunks", "entities", "queries"] 
            : [filter],
          limit: 50 
        }
      : "skip"
  )

  // Trigger API search when debounced query changes
  React.useEffect(() => {
    if (debouncedQuery.length >= 2) {
      setSearchParams({ q: debouncedQuery })
      search(debouncedQuery)
    }
  }, [debouncedQuery, setSearchParams, search])

  // Focus input on mount
  React.useEffect(() => {
    inputRef.current?.focus()
  }, [])

  // Combine results from both sources
  const combinedResults = React.useMemo(() => {
    const results: SearchResult[] = []
    
    // Add Convex results (local data)
    if (convexResults) {
      results.push(...convexResults.map((r: any) => ({
        type: r.type as SearchResult["type"],
        id: r.id,
        title: r.title,
        preview: r.preview,
        timestamp: r.timestamp,
        metadata: r.data
      })))
    }

    // Add API results (hybrid search from AI service)
    if (apiResults?.results) {
      for (const r of apiResults.results) {
        // Check if already in results (dedup by content hash)
        const exists = results.some(
          (existing) => 
            existing.id === r.document_id || 
            existing.id === r.chunk_id ||
            existing.title === r.filename
        )
        if (!exists) {
          results.push({
            type: r.source === "graph" ? "entity" : "chunk",
            id: r.chunk_id || r.document_id || `api-${results.length}`,
            title: r.filename || r.label || r.content?.substring(0, 50) || "Result",
            preview: r.content?.substring(0, 200) || "",
            score: r.score,
            metadata: r
          })
        }
      }
    }

    // Sort by timestamp (recent first) then by score
    results.sort((a, b) => {
      if (a.score && b.score) return b.score - a.score
      if (a.timestamp && b.timestamp) return b.timestamp - a.timestamp
      return 0
    })

    return results
  }, [convexResults, apiResults])

  // Filter results by type
  const filteredResults = React.useMemo(() => {
    if (filter === "all") return combinedResults
    return combinedResults.filter(r => r.type === filter.slice(0, -1)) // Remove 's' from plural
  }, [combinedResults, filter])

  // Group results by type for display
  const groupedResults = React.useMemo(() => {
    const groups: Record<string, SearchResult[]> = {
      documents: [],
      entities: [],
      chunks: [],
      queries: []
    }
    for (const result of filteredResults) {
      const key = result.type + "s"
      if (groups[key]) {
        groups[key].push(result)
      }
    }
    return groups
  }, [filteredResults])

  const handleClear = () => {
    setQuery("")
    setSearchParams({})
    inputRef.current?.focus()
  }

  const handleResultClick = (result: SearchResult) => {
    switch (result.type) {
      case "document":
        navigate(`/documents/${result.id}`)
        break
      case "chunk":
        // Navigate to document with chunk highlighted
        const docId = result.metadata?.document_id || result.metadata?.documentId
        if (docId) navigate(`/documents/${docId}`)
        break
      case "entity":
        // Navigate to insights/graph with entity selected
        navigate(`/insights?entity=${encodeURIComponent(result.title)}`)
        break
      case "query":
        // Navigate to ask sage with the question
        navigate(`/ask?q=${encodeURIComponent(result.title)}`)
        break
    }
  }

  const isLoading = apiLoading || isSearching || (debouncedQuery.length >= 2 && convexResults === undefined)

  const filterCounts = {
    all: combinedResults.length,
    documents: groupedResults.documents.length,
    entities: groupedResults.entities.length,
    chunks: groupedResults.chunks.length,
    queries: groupedResults.queries.length,
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Search Header */}
      <div className="space-y-4">
        <h2 className="text-3xl font-bold tracking-tight">Search</h2>
        
        {/* Search Input */}
        <div className="relative">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
          <Input 
            ref={inputRef}
            value={query} 
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search documents, entities, chunks, and past queries..."
            className="pl-12 pr-12 h-14 text-lg bg-sidebar-accent/30 border-none ring-1 ring-border/50 shadow-xl focus-visible:ring-primary/50"
          />
          {query && (
            <button 
              onClick={handleClear}
              className="absolute right-4 top-1/2 -translate-y-1/2 p-1 hover:bg-muted rounded"
            >
              <X className="w-4 h-4 text-muted-foreground" />
            </button>
          )}
          {isLoading && (
            <Loader2 className="absolute right-12 top-1/2 -translate-y-1/2 w-5 h-5 animate-spin text-primary/50" />
          )}
        </div>

        {/* Filter Tabs */}
        <div className="flex gap-2 flex-wrap">
          {([
            { id: "all", label: "All Results", icon: Database },
            { id: "documents", label: "Documents", icon: FileText },
            { id: "entities", label: "Entities", icon: Hash },
            { id: "chunks", label: "Chunks", icon: Activity },
            { id: "queries", label: "Past Queries", icon: MessageSquare },
          ] as const).map((f) => {
            const Icon = f.icon
            const count = filterCounts[f.id]
            return (
              <button
                key={f.id}
                onClick={() => setFilter(f.id)}
                className={cn(
                  "px-4 py-1.5 rounded-full text-xs font-medium border transition-all flex items-center gap-2",
                  filter === f.id 
                    ? "bg-primary text-primary-foreground border-primary" 
                    : "bg-background text-muted-foreground hover:border-primary/50"
                )}
              >
                <Icon className="w-3 h-3" />
                {f.label}
                <span className={cn(
                  "opacity-60 font-mono text-[10px]", 
                  filter === f.id ? "text-primary-foreground" : "text-muted-foreground"
                )}>
                  {count}
                </span>
              </button>
            )
          })}
        </div>
      </div>

      {/* Search Results */}
      <div className="space-y-8">
        {/* Loading State */}
        {isLoading && !combinedResults.length && (
          <div className="flex flex-col items-center justify-center py-20 gap-4">
            <Loader2 className="w-10 h-10 animate-spin text-primary/20" />
            <p className="text-sm text-muted-foreground font-mono animate-pulse">
              Searching knowledge base...
            </p>
          </div>
        )}

        {/* Empty Query State */}
        {!query && (
          <div className="text-center py-20 bg-muted/20 rounded-xl border border-dashed border-border/60">
            <Search className="w-12 h-12 mx-auto text-muted-foreground/30 mb-4" />
            <p className="text-sm font-medium">Start typing to search</p>
            <p className="text-xs text-muted-foreground mt-1">
              Search across documents, entities, chunks, and past queries
            </p>
          </div>
        )}

        {/* No Results State */}
        {!isLoading && query && filteredResults.length === 0 && (
          <div className="text-center py-20 bg-muted/20 rounded-xl border border-dashed border-border/60">
            <Database className="w-12 h-12 mx-auto text-muted-foreground/30 mb-4" />
            <p className="text-sm font-medium">No results found for "{query}"</p>
            <p className="text-xs text-muted-foreground mt-1">
              Try different keywords or upload more documents
            </p>
          </div>
        )}

        {/* Documents Section */}
        {(filter === "all" || filter === "documents") && groupedResults.documents.length > 0 && (
          <ResultSection
            title="Documents"
            icon={FileText}
            results={groupedResults.documents}
            onResultClick={handleResultClick}
          />
        )}

        {/* Entities Section */}
        {(filter === "all" || filter === "entities") && groupedResults.entities.length > 0 && (
          <ResultSection
            title="Entities"
            icon={Hash}
            results={groupedResults.entities}
            onResultClick={handleResultClick}
            columns={2}
          />
        )}

        {/* Chunks Section */}
        {(filter === "all" || filter === "chunks") && groupedResults.chunks.length > 0 && (
          <ResultSection
            title="Content Chunks"
            icon={Activity}
            results={groupedResults.chunks}
            onResultClick={handleResultClick}
          />
        )}

        {/* Queries Section */}
        {(filter === "all" || filter === "queries") && groupedResults.queries.length > 0 && (
          <ResultSection
            title="Past Queries"
            icon={MessageSquare}
            results={groupedResults.queries}
            onResultClick={handleResultClick}
          />
        )}
      </div>

      {/* Footer */}
      {filteredResults.length > 0 && (
        <div className="py-12 text-center space-y-4 border-t border-dashed border-border/40">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-sidebar-accent/30 text-muted-foreground">
            <Database className="w-6 h-6" />
          </div>
          <div>
            <p className="text-sm font-medium">
              Found {filteredResults.length} result{filteredResults.length !== 1 ? "s" : ""}
            </p>
            <p className="text-xs text-muted-foreground">
              Searched across documents, entities, and knowledge graph
            </p>
          </div>
          <Button variant="outline" size="sm" className="gap-2">
            <ExternalLink className="w-4 h-4" />
            Search Web instead
          </Button>
        </div>
      )}
    </div>
  )
}

// Reusable Result Section Component
function ResultSection({
  title,
  icon: Icon,
  results,
  onResultClick,
  columns = 1
}: {
  title: string
  icon: React.ComponentType<{ className?: string }>
  results: SearchResult[]
  onResultClick: (result: SearchResult) => void
  columns?: 1 | 2
}) {
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 text-muted-foreground px-1">
        <Icon className="w-4 h-4" />
        <h3 className="text-sm font-semibold uppercase tracking-wider">{title}</h3>
        <Badge variant="secondary" className="text-[10px]">{results.length}</Badge>
      </div>
      <div className={cn(
        "grid gap-3",
        columns === 2 && "grid-cols-1 md:grid-cols-2"
      )}>
        {results.map((result) => (
          <Card 
            key={result.id} 
            className="border-none bg-sidebar-accent/20 hover:bg-sidebar-accent/40 transition-colors cursor-pointer group shadow-none"
            onClick={() => onResultClick(result)}
          >
            <CardContent className="p-4 flex gap-4">
              <div className="w-10 h-10 rounded-lg bg-background border flex items-center justify-center shrink-0 group-hover:border-primary/50 transition-colors">
                {result.type === "document" && <FileText className="w-5 h-5 text-muted-foreground" />}
                {result.type === "entity" && <Hash className="w-5 h-5 text-primary" />}
                {result.type === "chunk" && <Activity className="w-5 h-5 text-muted-foreground" />}
                {result.type === "query" && <MessageSquare className="w-5 h-5 text-muted-foreground" />}
              </div>
              <div className="flex-1 min-w-0 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="font-bold text-sm group-hover:text-primary transition-colors truncate">
                    {result.title}
                  </h4>
                  <div className="flex items-center gap-2 shrink-0">
                    {result.score && (
                      <span className="text-[10px] text-muted-foreground font-mono">
                        {(result.score * 100).toFixed(0)}%
                      </span>
                    )}
                    <ChevronRight className="w-4 h-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity" />
                  </div>
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed line-clamp-2">
                  {result.preview}
                </p>
                {result.timestamp && (
                  <div className="flex items-center gap-1 text-[10px] text-muted-foreground/60">
                    <Clock className="w-3 h-3" />
                    {new Date(result.timestamp).toLocaleDateString()}
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}
