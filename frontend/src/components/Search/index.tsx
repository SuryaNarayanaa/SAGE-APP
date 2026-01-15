import * as React from "react"
import { 
  Search, 
  FileText, 
  MessageSquare, 
  Activity, 
  Filter, 
  ChevronRight,
  ExternalLink,
  Calendar,
  User,
  Hash
} from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { cn } from "@/lib/utils"

export function GlobalSearch() {
  const [query, setQuery] = React.useState("Revenue growth in Europe")
  const [filter, setFilter] = React.useState<"all" | "documents" | "entities" | "messages">("all")

  const results = {
    documents: [
      { id: 1, name: "Q4 Finance Report.pdf", snippet: "...revenue growth in Europe exceeded expectations by 12% in the final quarter...", date: "2 hours ago" },
      { id: 2, name: "Market Analysis Survey.csv", snippet: "...survey data indicates strong interest in Revenue growth opportunities across EMEA...", date: "Jan 10, 2026" }
    ],
    entities: [
      { name: "Revenue Growth", type: "Concept", connections: 42 },
      { name: "Europe", type: "Location", connections: 156 }
    ],
    messages: [
      { id: 101, content: "What are the main goals for Q4? Assistant: Based on the report, revenue growth in Europe is a top priority...", date: "Jan 14, 2026" }
    ]
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div className="space-y-4">
        <h2 className="text-3xl font-bold tracking-tight">Search Results</h2>
        <div className="relative">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
          <Input 
            value={query} 
            onChange={(e) => setQuery(e.target.value)}
            className="pl-12 h-14 text-lg bg-sidebar-accent/30 border-none ring-1 ring-border/50 shadow-xl focus-visible:ring-primary/50"
          />
        </div>
        <div className="flex gap-2">
          {[
            { id: "all", label: "All Results", count: 5 },
            { id: "documents", label: "Documents", count: 2 },
            { id: "entities", label: "Graph Entities", count: 2 },
            { id: "messages", label: "Past Queries", count: 1 },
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
        {/* Documents Section */}
        {(filter === "all" || filter === "documents") && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 text-muted-foreground px-1">
              <FileText className="w-4 h-4" />
              <h3 className="text-sm font-semibold uppercase tracking-wider">Documents</h3>
            </div>
            <div className="grid gap-3">
              {results.documents.map((doc) => (
                <Card key={doc.id} className="border-none bg-sidebar-accent/20 hover:bg-sidebar-accent/40 transition-colors cursor-pointer group shadow-none">
                  <CardContent className="p-4 flex gap-4">
                    <div className="w-12 h-12 rounded-lg bg-background border flex items-center justify-center shrink-0 group-hover:border-primary/50 transition-colors">
                      <FileText className="w-6 h-6 text-muted-foreground" />
                    </div>
                    <div className="flex-1 min-w-0 space-y-1">
                      <div className="flex items-center justify-between">
                        <h4 className="font-bold group-hover:text-primary transition-colors">{doc.name}</h4>
                        <span className="text-[10px] text-muted-foreground font-mono uppercase">{doc.date}</span>
                      </div>
                      <p className="text-sm text-muted-foreground leading-relaxed">
                        {doc.snippet.split(new RegExp(`(${query})`, 'gi')).map((part, i) => (
                          part.toLowerCase() === query.toLowerCase() 
                            ? <mark key={i} className="bg-primary/20 text-foreground rounded-sm px-0.5">{part}</mark> 
                            : part
                        ))}
                      </p>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {/* Entities Section */}
        {(filter === "all" || filter === "entities") && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 text-muted-foreground px-1">
              <Activity className="w-4 h-4" />
              <h3 className="text-sm font-semibold uppercase tracking-wider">Graph Knowledge</h3>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {results.entities.map((ent, i) => (
                <Card key={i} className="border-none bg-sidebar-accent/20 hover:bg-sidebar-accent/40 transition-colors cursor-pointer group shadow-none">
                   <CardContent className="p-4 flex items-center justify-between">
                      <div className="flex items-center gap-3">
                         <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center">
                            <Hash className="w-5 h-5 text-primary" />
                         </div>
                         <div>
                            <h4 className="font-bold text-sm group-hover:text-primary transition-colors">{ent.name}</h4>
                            <Badge variant="outline" className="text-[10px] uppercase font-mono mt-0.5">{ent.type}</Badge>
                         </div>
                      </div>
                      <div className="text-right">
                         <div className="text-xs font-bold font-mono">{ent.connections}</div>
                         <div className="text-[10px] text-muted-foreground uppercase">Connections</div>
                      </div>
                   </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {/* Messages Section */}
        {(filter === "all" || filter === "messages") && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 text-muted-foreground px-1">
              <MessageSquare className="w-4 h-4" />
              <h3 className="text-sm font-semibold uppercase tracking-wider">Past Conversations</h3>
            </div>
            <div className="grid gap-3">
              {results.messages.map((msg) => (
                <Card key={msg.id} className="border-none bg-sidebar-accent/20 hover:bg-sidebar-accent/40 transition-colors cursor-pointer group shadow-none">
                   <CardContent className="p-4 space-y-2">
                      <div className="flex items-center justify-between text-[10px] text-muted-foreground font-mono uppercase">
                         <span className="flex items-center gap-1"><Calendar className="w-3 h-3" /> {msg.date}</span>
                         <span className="flex items-center gap-1"><User className="w-3 h-3" /> Assistant</span>
                      </div>
                      <p className="text-sm text-muted-foreground italic line-clamp-2">
                        "{msg.content}"
                      </p>
                      <div className="flex justify-end pt-1">
                         <Button variant="ghost" size="sm" className="text-[10px] h-6 gap-2">
                            View Thread
                            <ChevronRight className="w-3 h-3" />
                         </Button>
                      </div>
                   </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="py-12 text-center space-y-4 border-t border-dashed">
         <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-sidebar-accent/30 text-muted-foreground">
            <Search className="w-6 h-6" />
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
