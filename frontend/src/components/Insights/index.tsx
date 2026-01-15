import * as React from "react"
import { 
  Network, 
  Search, 
  ZoomIn, 
  ZoomOut, 
  Maximize2, 
  Layers,
  Activity,
  Box,
  Share2
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"

export function Insights() {
  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Insights Explorer</h2>
          <p className="text-muted-foreground">Visualize relationships and entities across your knowledge graph.</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" className="gap-2">
            <Share2 className="w-4 h-4" />
            Share Graph
          </Button>
          <Button size="sm" className="gap-2">
            <Box className="w-4 h-4" />
            Export Nodes
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Sidebar Controls */}
        <div className="space-y-4">
          <Card className="border-none bg-sidebar-accent/30 shadow-none">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-semibold">Graph Filters</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <label className="text-xs text-muted-foreground uppercase font-medium">Entity Types</label>
                <div className="flex flex-wrap gap-2">
                  {["Organizations", "Persons", "Concepts", "Dates", "Locations"].map(t => (
                    <Badge key={t} variant="secondary" className="cursor-pointer hover:bg-primary/20 transition-colors">
                      {t}
                    </Badge>
                  ))}
                </div>
              </div>
              <div className="space-y-2 pt-2 border-t border-border/50">
                <label className="text-xs text-muted-foreground uppercase font-medium">Relationship Strength</label>
                <div className="h-1.5 w-full bg-background rounded-full overflow-hidden">
                  <div className="h-full bg-primary w-2/3" />
                </div>
                <div className="flex justify-between text-[10px] text-muted-foreground">
                  <span>Weak</span>
                  <span>Strong</span>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card className="border-none bg-sidebar-accent/30 shadow-none">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-semibold">Recent Entities</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {[
                { name: "Strategic AI", type: "Concept", connections: 42 },
                { name: "Global Finance", type: "Organization", connections: 12 },
                { name: "Q4 Roadmap", type: "Concept", connections: 28 },
              ].map((ent, i) => (
                <div key={i} className="flex items-center justify-between text-xs">
                  <span className="font-medium">{ent.name}</span>
                  <span className="text-muted-foreground">{ent.connections} nodes</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        {/* Main Graph View Area */}
        <div className="lg:col-span-3">
          <Card className="border-none bg-sidebar-accent/50 shadow-none h-[600px] relative overflow-hidden group">
            {/* Visual Placeholder for Graph */}
            <div className="absolute inset-0 flex items-center justify-center pointer-events-none opacity-20">
              <Network className="w-64 h-64 text-primary" />
            </div>
            
            {/* Mock Graph Nodes */}
            {[...Array(12)].map((_, i) => (
              <div 
                key={i} 
                className="absolute w-4 h-4 rounded-full bg-primary/40 border border-primary animate-pulse"
                style={{ 
                  top: `${20 + Math.random() * 60}%`, 
                  left: `${20 + Math.random() * 60}%`,
                  animationDelay: `${Math.random() * 2}s`,
                  animationDuration: `${3 + Math.random() * 2}s`
                }}
              />
            ))}

            <div className="absolute top-4 left-4 flex flex-col gap-2">
              <Button variant="secondary" size="icon" className="w-8 h-8 rounded-lg shadow-lg">
                <ZoomIn className="w-4 h-4" />
              </Button>
              <Button variant="secondary" size="icon" className="w-8 h-8 rounded-lg shadow-lg">
                <ZoomOut className="w-4 h-4" />
              </Button>
              <Button variant="secondary" size="icon" className="w-8 h-8 rounded-lg shadow-lg">
                <Maximize2 className="w-4 h-4" />
              </Button>
            </div>

            <div className="absolute bottom-6 left-1/2 -translate-x-1/2 px-6 py-3 rounded-2xl bg-background/80 backdrop-blur-md border shadow-2xl flex items-center gap-6">
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 rounded-full bg-primary" />
                <span className="text-xs font-medium">Entities</span>
              </div>
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 rounded-full bg-purple-500" />
                <span className="text-xs font-medium">Relationships</span>
              </div>
              <div className="flex items-center gap-2 border-l pl-6">
                <Activity className="w-4 h-4 text-emerald-500" />
                <span className="text-xs font-bold font-mono">15,412 Total Nodes</span>
              </div>
            </div>

            {/* Overlay for "Loading/Empty" state */}
            <div className="absolute inset-0 flex items-center justify-center bg-background/20 backdrop-blur-[2px]">
              <div className="text-center space-y-4">
                <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-background border shadow-xl">
                  <Activity className="w-6 h-6 text-primary animate-spin" />
                </div>
                <div>
                  <h3 className="font-bold">Generating Graph Visualization</h3>
                  <p className="text-sm text-muted-foreground">This may take a few seconds for large datasets.</p>
                </div>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  )
}
