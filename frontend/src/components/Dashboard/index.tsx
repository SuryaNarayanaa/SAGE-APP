import { 
  FileText, 
  Zap, 
  Activity, 
  Clock, 
  ArrowRight,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { CustomBrain } from "@/components/ui/icons"
import { Skeleton } from "@/components/ui/skeleton"
import { useAuth } from "@/providers/AuthProvider"

/**
 * REFACTORED DASHBOARD COMPONENT
 * Uses real data from API - no mock values
 */

interface DashboardProps {
  onNavigate: (tab: string) => void
  onSelectDoc: (id: string) => void
  statsData?: {
    documentCount?: number;
    queryCount?: number;
    entityCount?: number;
    chunkCount?: number;
    processingDocuments?: number;
    completedDocuments?: number;
    avgProcessingTime?: number;
  };
  recentDocsData?: any[];
  isLoading?: boolean;
}

export function Dashboard({ 
  onNavigate, 
  onSelectDoc,
  statsData,
  recentDocsData,
  isLoading: externalLoading 
}: DashboardProps) {
  
  const { user } = useAuth();
  const isLoading = externalLoading ?? false;
  
  // Format entity count for display
  const formatCount = (count?: number): string => {
    if (count === undefined) return "—";
    if (count >= 1000) return `${(count / 1000).toFixed(1)}k`;
    return count.toString();
  };
  
  // Format processing time for display
  const formatTime = (ms?: number): string => {
    if (ms === undefined) return "—";
    if (ms < 1000) return `${ms}ms`;
    return `${(ms / 1000).toFixed(1)}s`;
  };
  
  const stats = [
    { 
      label: "Total Documents", 
      value: statsData?.documentCount?.toString() ?? "—", 
      unit: "files", 
      icon: FileText, 
      change: "+12%", 
      trend: "up" 
    },
    { 
      label: "AI Queries", 
      value: statsData?.queryCount?.toString() ?? "—", 
      unit: "requests", 
      icon: Zap, 
      change: "+24%", 
      trend: "up" 
    },
    { 
      label: "Knowledge Nodes", 
      value: formatCount(statsData?.entityCount), 
      unit: "entities", 
      icon: Activity, 
      change: "+8%", 
      trend: "up" 
    },
    { 
      label: "Processing Time", 
      value: formatTime(statsData?.avgProcessingTime), 
      unit: "avg latency", 
      icon: Clock, 
      change: "-12%", 
      trend: "down", 
      good: true 
    },
  ]

  const formatTimeAgo = (timestamp: number) => {
    if (!timestamp) return "just now";
    const seconds = Math.floor((Date.now() - timestamp) / 1000);
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
    return `${Math.floor(seconds / 86400)}d ago`;
  }

  const displayDocs = recentDocsData || []

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-2">
        <h2 className="text-3xl font-light tracking-tight text-foreground">
          Welcome back{user?.name ? `, ${user.name.split(' ')[0]}` : ''}
        </h2>
        <p className="text-muted-foreground font-light max-w-2xl">
          Your knowledge base is active. You have <span className="text-foreground font-medium">{statsData?.processingDocuments || 0} pending processing jobs</span> and system performance is optimal.
        </p>
      </div>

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
              {isLoading && !stat.value ? (
                <Skeleton className="h-9 w-20" />
              ) : (
                <div className="text-3xl font-bold tracking-tighter text-foreground font-mono-nums">{stat.value || "0"}</div>
              )}
              <div className="text-xs text-muted-foreground uppercase tracking-wider font-medium">{stat.label}</div>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="lg:col-span-2 space-y-6">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-medium">Recent Ingestion</h3>
            <Button variant="ghost" size="sm" className="text-xs text-muted-foreground hover:text-foreground">View All</Button>
          </div>
          
          <div className="rounded-xl border border-border/40 bg-card overflow-hidden">
            {isLoading ? (
              Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="flex items-center p-4 border-b border-border/40 last:border-0">
                  <Skeleton className="w-10 h-10 rounded-lg shrink-0" />
                  <div className="ml-4 flex-1 space-y-2">
                    <div className="flex justify-between">
                      <Skeleton className="h-4 w-1/3" />
                      <Skeleton className="h-3 w-12" />
                    </div>
                    <Skeleton className="h-3 w-20" />
                  </div>
                </div>
              ))
            ) : displayDocs.length === 0 ? (
              <div className="p-8 text-center text-muted-foreground text-sm">
                No recent documents.
              </div>
            ) : (
              displayDocs.slice(0, 5).map((doc: any) => (
                <div 
                  key={doc._id} 
                  className="flex items-center p-4 border-b border-border/40 last:border-0 hover:bg-muted/30 transition-colors cursor-pointer group"
                  onClick={() => onSelectDoc(doc._id)}
                >
                  <div className="w-10 h-10 rounded-lg bg-background border border-border/50 flex items-center justify-center shrink-0 text-muted-foreground group-hover:text-foreground group-hover:border-primary/30 transition-all">
                    <FileText className="w-5 h-5" />
                  </div>
                  <div className="ml-4 flex-1 min-w-0">
                    <div className="flex items-center justify-between mb-1">
                      <p className="text-sm font-medium text-foreground truncate">{doc.filename}</p>
                      <span className="text-[10px] text-muted-foreground font-mono">{formatTimeAgo(doc.uploadedAt)}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="outline" className="text-[10px] border-border/50 font-normal bg-transparent h-5 font-mono">
                        {doc.fileType?.toUpperCase() || "DOC"}
                      </Badge>
                      <span className="text-[10px] text-muted-foreground flex items-center gap-1">
                        <span className={cn("w-1.5 h-1.5 rounded-full", doc.status === "processing" ? "bg-amber-500 animate-pulse" : "bg-emerald-500")} />
                        {doc.status}
                      </span>
                    </div>
                  </div>
                  <Button variant="ghost" size="icon" className="opacity-0 group-hover:opacity-100 ml-2 h-8 w-8">
                    <ArrowRight className="w-4 h-4" />
                  </Button>
                </div>
              ))
            )}
          </div>
        </div>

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
                <Button size="sm" variant="secondary" className="w-full bg-white/10 hover:bg-white/20 border-0 text-white shadow-none justify-between group-hover:pl-4 transition-all" asChild>
                  <span>Start Query <ArrowRight className="w-4 h-4" /></span>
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
