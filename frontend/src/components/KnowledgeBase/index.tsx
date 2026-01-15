import * as React from "react"
import { 
  FileText, 
  Search, 
  Filter, 
  Download, 
  MoreVertical,
  ExternalLink,
  CheckCircle2,
  Clock,
  AlertCircle
} from "lucide-react"
import { 
  Card, 
  CardContent, 
  CardHeader, 
} from "@/components/ui/card"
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

interface KnowledgeBaseProps {
  onSelectDoc: (id: string) => void
}

export function KnowledgeBase({ onSelectDoc }: KnowledgeBaseProps) {
  const documents = [
    { id: 1, name: "Q4 Finance Report.pdf", type: "PDF", size: "2.4 MB", status: "Completed", date: "Jan 14, 2026", nodes: 452 },
    { id: 2, name: "Project Roadmap 2026.docx", type: "Word", size: "1.1 MB", status: "Completed", date: "Jan 12, 2026", nodes: 128 },
    { id: 3, name: "Team Sync Recording.mp4", type: "Video", size: "156 MB", status: "Processing", date: "Jan 15, 2026", nodes: 0 },
    { id: 4, name: "Market Analysis Survey.csv", type: "CSV", size: "450 KB", status: "Failed", date: "Jan 10, 2026", nodes: 0 },
    { id: 5, name: "Legal Terms v2.pdf", type: "PDF", size: "890 KB", status: "Completed", date: "Jan 08, 2026", nodes: 312 },
    { id: 6, name: "Product Specs - Alpha.pdf", type: "PDF", size: "3.2 MB", status: "Completed", date: "Jan 05, 2026", nodes: 567 },
  ]

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "Completed": return <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
      case "Processing": return <Clock className="w-3.5 h-3.5 text-amber-500 animate-pulse" />
      case "Failed": return <AlertCircle className="w-3.5 h-3.5 text-destructive" />
      default: return null
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-light tracking-tight text-foreground">Knowledge Base</h2>
          <p className="text-muted-foreground font-light text-sm">Manage your source documents and monitor extraction status.</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" className="gap-2 h-8 text-xs border-border/60 font-mono">
            <Download className="w-3.5 h-3.5" />
            EXPORT
          </Button>
          <Button size="sm" className="gap-2 h-8 text-xs bg-primary text-primary-foreground hover:bg-primary/90 font-mono tracking-wider">
            <FileText className="w-3.5 h-3.5" />
            UPLOAD
          </Button>
        </div>
      </div>

      <div className="border border-border/40 rounded-xl overflow-hidden bg-card/50 backdrop-blur-sm">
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

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-muted/30 text-muted-foreground text-[10px] uppercase tracking-wider font-medium font-mono">
              <tr>
                <th className="py-3 px-4 font-medium">Name</th>
                <th className="py-3 px-4 font-medium w-32">Status</th>
                <th className="py-3 px-4 font-medium w-24 hidden md:table-cell">Nodes</th>
                <th className="py-3 px-4 font-medium w-32 hidden lg:table-cell">Added</th>
                <th className="py-3 px-4 font-medium w-16 text-right"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/30">
              {documents.map((doc) => (
                <tr 
                  key={doc.id} 
                  className="group hover:bg-muted/40 transition-colors cursor-pointer"
                  onClick={() => onSelectDoc(String(doc.id))}
                >
                  <td className="py-3 px-4">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded bg-background border border-border/50 flex items-center justify-center text-muted-foreground group-hover:text-foreground group-hover:border-primary/30 transition-all">
                        <FileText className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <p className="font-medium text-foreground truncate max-w-[200px] sm:max-w-xs text-sm">{doc.name}</p>
                        <p className="text-[10px] text-muted-foreground font-mono">{doc.size} • {doc.type}</p>
                      </div>
                    </div>
                  </td>
                  <td className="py-3 px-4">
                    <div className="flex items-center gap-2">
                      {getStatusIcon(doc.status)}
                      <span className={cn(
                        "text-xs font-medium",
                        doc.status === "Completed" ? "text-foreground" : "text-muted-foreground"
                      )}>{doc.status}</span>
                    </div>
                  </td>
                  <td className="py-3 px-4 hidden md:table-cell">
                    <Badge variant="secondary" className="bg-muted/50 text-muted-foreground font-mono text-[10px] h-5 border-0">
                      {doc.nodes}
                    </Badge>
                  </td>
                  <td className="py-3 px-4 text-xs text-muted-foreground hidden lg:table-cell font-mono">
                    {doc.date}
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
                          <DropdownMenuItem className="text-destructive focus:text-destructive">Delete</DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        
        <div className="p-4 border-t border-border/40 flex items-center justify-between text-xs text-muted-foreground">
          <span className="font-mono">Showing 6 of 128 documents</span>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" className="h-7 text-xs px-2 border-border/40" disabled>Previous</Button>
            <Button variant="outline" size="sm" className="h-7 text-xs px-2 border-border/40">Next</Button>
          </div>
        </div>
      </div>
    </div>
  )
}
