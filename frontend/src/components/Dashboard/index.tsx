import * as React from "react"
import { 
  FileText, 
  Zap, 
  Activity, 
  Clock, 
  ArrowUpRight,
  Plus,
  ArrowRight,
  MoreHorizontal,
  MessageSquare
} from "lucide-react"
import { Card, CardContent } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { CustomBrain } from "@/components/ui/icons"

interface DashboardProps {
  onNavigate: (tab: string) => void
  onSelectDoc: (id: string) => void
}

export function Dashboard({ onNavigate, onSelectDoc }: DashboardProps) {
  const stats = [
    { label: "Total Documents", value: "128", unit: "files", icon: FileText, change: "+12%", trend: "up" },
    { label: "AI Queries", value: "2.4k", unit: "requests", icon: Zap, change: "+24%", trend: "up" },
    { label: "Knowledge Nodes", value: "15.4k", unit: "entities", icon: Activity, change: "+8%", trend: "up" },
    { label: "Processing Time", value: "1.2s", unit: "avg latency", icon: Clock, change: "-12%", trend: "down", good: true },
  ]

  const recentDocs = [
    { name: "Q4 Finance Report.pdf", type: "PDF", date: "2h ago", status: "Processed" },
    { name: "Project Roadmap 2026.docx", type: "Word", date: "5h ago", status: "Processed" },
    { name: "Team Sync Recording.mp4", type: "Video", date: "1d ago", status: "Processing" },
    { name: "Competitor Analysis.pdf", type: "PDF", date: "2d ago", status: "Processed" },
  ]

  return (
    <div className="space-y-8">
      {/* Header Section */}
      <div className="flex flex-col gap-2">
        <h2 className="text-3xl font-light tracking-tight text-foreground">Welcome back, John</h2>
        <p className="text-muted-foreground font-light max-w-2xl">
          Your knowledge base is active. You have <span className="text-foreground font-medium">3 pending processing jobs</span> and system performance is optimal.
        </p>
      </div>

      {/* KPI Grid - Minimalist */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((stat, i) => (
          <div key={i} className="group relative p-6 bg-card rounded-xl border border-border/40 hover:border-border transition-all">
            <div className="flex items-center justify-between mb-4">
              <stat.icon className="w-5 h-5 text-muted-foreground group-hover:text-primary transition-colors" />
              <span className={cn(
                "text-xs font-medium px-1.5 py-0.5 rounded",
                (stat.trend === "up" || stat.good) ? "bg-emerald-500/10 text-emerald-500" : "bg-muted text-muted-foreground"
              )}>
                {stat.change}
              </span>
            </div>
            <div className="space-y-1">
              <div className="text-3xl font-bold tracking-tighter text-foreground font-mono-nums">{stat.value}</div>
              <div className="text-xs text-muted-foreground uppercase tracking-wider font-medium">{stat.label}</div>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Main Content Area: Recent Activity & Quick Actions */}
        <div className="lg:col-span-2 space-y-6">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-medium">Recent Ingestion</h3>
            <Button variant="ghost" size="sm" className="text-xs text-muted-foreground hover:text-foreground">View All</Button>
          </div>
          
          <div className="rounded-xl border border-border/40 bg-card overflow-hidden">
            {recentDocs.map((doc, i) => (
              <div 
                key={i} 
                className="flex items-center p-4 border-b border-border/40 last:border-0 hover:bg-muted/30 transition-colors cursor-pointer group"
                onClick={() => onSelectDoc(String(i))}
              >
                <div className="w-10 h-10 rounded-lg bg-background border border-border/50 flex items-center justify-center shrink-0 text-muted-foreground group-hover:text-foreground group-hover:border-primary/30 transition-all">
                  <FileText className="w-5 h-5" />
                </div>
                <div className="ml-4 flex-1 min-w-0">
                  <div className="flex items-center justify-between mb-1">
                    <p className="text-sm font-medium text-foreground truncate">{doc.name}</p>
                    <span className="text-[10px] text-muted-foreground font-mono">{doc.date}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="outline" className="text-[10px] border-border/50 font-normal bg-transparent h-5 font-mono">
                      {doc.type}
                    </Badge>
                    <span className="text-[10px] text-muted-foreground flex items-center gap-1">
                      <span className={cn("w-1.5 h-1.5 rounded-full", doc.status === "Processing" ? "bg-amber-500 animate-pulse" : "bg-emerald-500")} />
                      {doc.status}
                    </span>
                  </div>
                </div>
                <Button variant="ghost" size="icon" className="opacity-0 group-hover:opacity-100 ml-2 h-8 w-8">
                  <ArrowRight className="w-4 h-4" />
                </Button>
              </div>
            ))}
          </div>
        </div>

        {/* Sidebar: Quick Actions & Graph Preview */}
        <div className="space-y-6">
          <div className="rounded-xl bg-gradient-to-br from-primary/80 to-indigo-600 p-6 text-primary-foreground shadow-lg relative overflow-hidden group cursor-pointer" onClick={() => onNavigate("query")}>
            <div className="absolute top-0 right-0 -mt-10 -mr-10 w-40 h-40 bg-white/10 rounded-full blur-3xl group-hover:scale-110 transition-transform duration-700" />
            
            <div className="relative z-10 space-y-4">
              <div className="w-10 h-10 rounded-lg bg-white/20 flex items-center justify-center backdrop-blur-sm shadow-inner">
                <CustomBrain className="w-5 h-5 text-white" />
              </div>
              <div>
                <h3 className="text-lg font-bold">Ask SAGE</h3>
                <p className="text-primary-foreground/80 text-xs mt-1 leading-relaxed">
                  Query your knowledge graph with natural language. SAGE connects the dots.
                </p>
              </div>
              <div className="pt-2">
                <Button size="sm" variant="secondary" className="w-full bg-white/10 hover:bg-white/20 border-0 text-white shadow-none justify-between group-hover:pl-4 transition-all">
                  Start Query <ArrowRight className="w-4 h-4" />
                </Button>
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-border/40 bg-card p-5 space-y-4">
            <h3 className="text-sm font-medium text-foreground">System Status</h3>
            <div className="space-y-3">
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted-foreground">Vector Index</span>
                <span className="text-emerald-500 font-medium font-mono">Healthy</span>
              </div>
              <div className="w-full bg-muted/50 h-1.5 rounded-full overflow-hidden">
                <div className="bg-emerald-500 h-full w-full" />
              </div>
              
              <div className="flex items-center justify-between text-xs pt-1">
                <span className="text-muted-foreground">Graph Node Sync</span>
                <span className="text-primary font-medium font-mono">Syncing...</span>
              </div>
              <div className="w-full bg-muted/50 h-1.5 rounded-full overflow-hidden">
                <div className="bg-primary h-full w-[85%] animate-pulse" />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
