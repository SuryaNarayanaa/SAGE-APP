import { useState, useEffect, useRef, useCallback } from "react"
import ForceGraph2D from "react-force-graph-2d"
import { 
  Network, 
  ZoomIn, 
  ZoomOut, 
  Maximize2, 
  Activity,
  Box,
  Share2,
  Search,
  RefreshCw,
  AlertCircle,
  Loader2,
  X
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Input } from "@/components/ui/input"
import { 
  useGraphStats, 
  useFullGraph, 
  useGraphSearch,
  type GraphNode
} from "@/hooks/useAPI"

// Entity type colors matching backend
const ENTITY_COLORS: Record<string, string> = {
  PERSON: "#FF6B6B",
  ORGANIZATION: "#4ECDC4",
  LOCATION: "#45B7D1",
  DATE: "#96CEB4",
  EVENT: "#FFEAA7",
  CONCEPT: "#DDA0DD",
  PRODUCT: "#98D8C8",
  TECHNOLOGY: "#F7DC6F",
  DOCUMENT: "#85C1E9",
  CHUNK: "#D7BDE2",
  OTHER: "#AEB6BF",
  document: "#85C1E9",
  chunk: "#D7BDE2",
}

const ENTITY_TYPES = [
  "PERSON",
  "ORGANIZATION", 
  "CONCEPT",
  "LOCATION",
  "DATE",
  "EVENT",
  "TECHNOLOGY",
  "PRODUCT"
]

interface ForceGraphNode extends GraphNode {
  x?: number;
  y?: number;
  vx?: number;
  vy?: number;
}

interface ForceGraphLink {
  source: string | ForceGraphNode;
  target: string | ForceGraphNode;
  label: string;
  weight: number;
}

interface ForceGraphData {
  nodes: ForceGraphNode[];
  links: ForceGraphLink[];
}

export function Insights() {
  const graphRef = useRef<any>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const [dimensions, setDimensions] = useState({ width: 800, height: 600 })
  const [searchQuery, setSearchQuery] = useState("")
  const [activeFilters, setActiveFilters] = useState<string[]>([])
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null)
  const [forceGraphData, setForceGraphData] = useState<ForceGraphData | null>(null)

  // Fetch graph data
  const { stats, isLoading: statsLoading, refresh: refreshStats } = useGraphStats()
  const { graphData, isLoading: graphLoading, error: graphError, refresh: refreshGraph } = useFullGraph(200)
  const { searchGraph, graphData: searchResults, isLoading: searchLoading } = useGraphSearch()

  // Update dimensions on resize
  useEffect(() => {
    const updateDimensions = () => {
      if (containerRef.current) {
        const rect = containerRef.current.getBoundingClientRect()
        setDimensions({ width: rect.width, height: rect.height })
      }
    }

    updateDimensions()
    window.addEventListener("resize", updateDimensions)
    return () => window.removeEventListener("resize", updateDimensions)
  }, [])

  // Transform graph data for react-force-graph
  useEffect(() => {
    const sourceData = searchResults || graphData
    if (!sourceData) {
      setForceGraphData(null)
      return
    }

    // Filter by active entity types if any are selected
    let filteredNodes = sourceData.nodes
    if (activeFilters.length > 0) {
      filteredNodes = sourceData.nodes.filter(
        node => activeFilters.includes(node.type) || node.type === "document" || node.type === "chunk"
      )
    }

    const nodeIds = new Set(filteredNodes.map(n => n.id))
    const filteredLinks = sourceData.links.filter(
      link => nodeIds.has(link.source as string) && nodeIds.has(link.target as string)
    )

    setForceGraphData({
      nodes: filteredNodes.map(n => ({ ...n })),
      links: filteredLinks.map(l => ({ ...l }))
    })
  }, [graphData, searchResults, activeFilters])

  // Handle search
  const handleSearch = useCallback(async () => {
    if (searchQuery.trim()) {
      await searchGraph(searchQuery, activeFilters.length > 0 ? activeFilters : undefined, 50)
    }
  }, [searchQuery, activeFilters, searchGraph])

  // Clear search
  const clearSearch = useCallback(() => {
    setSearchQuery("")
    refreshGraph()
  }, [refreshGraph])

  // Toggle filter
  const toggleFilter = (type: string) => {
    setActiveFilters(prev => 
      prev.includes(type) 
        ? prev.filter(t => t !== type)
        : [...prev, type]
    )
  }

  // Zoom controls
  const handleZoomIn = () => {
    if (graphRef.current) {
      graphRef.current.zoom(graphRef.current.zoom() * 1.5, 400)
    }
  }

  const handleZoomOut = () => {
    if (graphRef.current) {
      graphRef.current.zoom(graphRef.current.zoom() / 1.5, 400)
    }
  }

  const handleFitView = () => {
    if (graphRef.current) {
      graphRef.current.zoomToFit(400, 50)
    }
  }

  // Refresh all data
  const handleRefresh = () => {
    refreshStats()
    refreshGraph()
  }

  // Share graph
  const handleShare = () => {
    const url = window.location.href;
    navigator.clipboard.writeText(url);
    alert("Link copied to clipboard!");
  }

  // Export graph data
  const handleExport = () => {
    if (!forceGraphData) return;
    const dataStr = JSON.stringify(forceGraphData, null, 2);
    const dataUri = 'data:application/json;charset=utf-8,'+ encodeURIComponent(dataStr);
    const exportFileDefaultName = 'sage-knowledge-graph.json';
    const linkElement = document.createElement('a');
    linkElement.setAttribute('href', dataUri);
    linkElement.setAttribute('download', exportFileDefaultName);
    linkElement.click();
  }

  // Node click handler
  const handleNodeClick = useCallback((node: ForceGraphNode) => {
    setSelectedNode(node)
    if (graphRef.current) {
      graphRef.current.centerAt(node.x, node.y, 500)
      graphRef.current.zoom(3, 500)
    }
  }, [])

  // Calculate entity counts from current data
  const entityCounts = forceGraphData?.nodes.reduce((acc, node) => {
    const type = node.type || "OTHER"
    acc[type] = (acc[type] || 0) + 1
    return acc
  }, {} as Record<string, number>) || {}

  const isLoading = statsLoading || graphLoading || searchLoading
  const hasData = forceGraphData && forceGraphData.nodes.length > 0

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Knowledge Graph</h2>
          <p className="text-muted-foreground">
            Visualize relationships and entities across your knowledge base.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" className="gap-2" onClick={handleRefresh}>
            <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
          <Button variant="outline" size="sm" className="gap-2" onClick={handleShare}>
            <Share2 className="w-4 h-4" />
            Share
          </Button>
          <Button size="sm" className="gap-2" onClick={handleExport}>
            <Box className="w-4 h-4" />
            Export
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Sidebar Controls */}
        <div className="space-y-4">
          {/* Search */}
          <Card className="border-none bg-sidebar-accent/30 shadow-none">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-semibold">Search Entities</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex gap-2">
                <Input
                  placeholder="Search..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                  className="h-8 text-sm"
                />
                <Button size="sm" variant="secondary" onClick={handleSearch} disabled={searchLoading}>
                  <Search className="w-4 h-4" />
                </Button>
              </div>
              {searchQuery && (
                <Button size="sm" variant="ghost" className="w-full text-xs" onClick={clearSearch}>
                  Clear Search
                </Button>
              )}
            </CardContent>
          </Card>

          {/* Filters */}
          <Card className="border-none bg-sidebar-accent/30 shadow-none">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-semibold">Entity Types</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap gap-2">
                {ENTITY_TYPES.map(type => (
                  <Badge 
                    key={type} 
                    variant={activeFilters.includes(type) ? "default" : "secondary"}
                    className="cursor-pointer hover:bg-primary/20 transition-colors text-xs"
                    style={{
                      backgroundColor: activeFilters.includes(type) ? ENTITY_COLORS[type] : undefined,
                      color: activeFilters.includes(type) ? "#000" : undefined
                    }}
                    onClick={() => toggleFilter(type)}
                  >
                    {type.toLowerCase()}
                    {entityCounts[type] ? ` (${entityCounts[type]})` : ''}
                  </Badge>
                ))}
              </div>
              {activeFilters.length > 0 && (
                <Button 
                  size="sm" 
                  variant="ghost" 
                  className="w-full text-xs"
                  onClick={() => setActiveFilters([])}
                >
                  Clear Filters
                </Button>
              )}
            </CardContent>
          </Card>

          {/* Stats */}
          <Card className="border-none bg-sidebar-accent/30 shadow-none">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-semibold">Graph Statistics</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {statsLoading ? (
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Loader2 className="w-3 h-3 animate-spin" />
                  Loading stats...
                </div>
              ) : stats ? (
                <div className="space-y-2 text-xs">
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Total Nodes</span>
                    <span className="font-mono font-bold">{stats.total_nodes?.toLocaleString() || 0}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Relationships</span>
                    <span className="font-mono font-bold">{stats.total_relationships?.toLocaleString() || 0}</span>
                  </div>
                  <div className="border-t pt-2 mt-2">
                    {stats.node_counts && Object.entries(stats.node_counts).slice(0, 5).map(([key, value]) => (
                      <div key={key} className="flex justify-between py-0.5">
                        <span className="text-muted-foreground">{key}</span>
                        <span className="font-mono">{(value as number).toLocaleString()}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="text-xs text-muted-foreground">No stats available</div>
              )}
            </CardContent>
          </Card>

          {/* Selected Node */}
          {selectedNode && (
            <Card className="border-none bg-sidebar-accent/30 shadow-none">
              <CardHeader className="pb-2 flex flex-row items-center justify-between">
                <CardTitle className="text-sm font-semibold">Selected Entity</CardTitle>
                <Button size="sm" variant="ghost" className="h-6 w-6 p-0" onClick={() => setSelectedNode(null)}>
                  <X className="w-3 h-3" />
                </Button>
              </CardHeader>
              <CardContent className="space-y-2">
                <div className="flex items-center gap-2">
                  <div 
                    className="w-3 h-3 rounded-full" 
                    style={{ backgroundColor: ENTITY_COLORS[selectedNode.type] || ENTITY_COLORS.OTHER }}
                  />
                  <span className="font-medium text-sm">{selectedNode.label}</span>
                </div>
                <Badge variant="secondary" className="text-xs">
                  {selectedNode.type}
                </Badge>
                {selectedNode.metadata && Object.keys(selectedNode.metadata).length > 0 && (
                  <div className="text-xs text-muted-foreground mt-2 space-y-1">
                    {Object.entries(selectedNode.metadata).slice(0, 3).map(([key, value]) => (
                      <div key={key} className="truncate">
                        <span className="font-medium">{key}:</span> {String(value).slice(0, 50)}
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </div>

        {/* Main Graph View Area */}
        <div className="lg:col-span-3">
          <Card 
            ref={containerRef}
            className="border-none bg-sidebar-accent/50 shadow-none h-[600px] relative overflow-hidden"
          >
            {/* Graph Visualization */}
            {hasData ? (
              <ForceGraph2D
                ref={graphRef}
                graphData={forceGraphData}
                width={dimensions.width}
                height={dimensions.height}
                nodeLabel={(node: ForceGraphNode) => `${node.label} (${node.type})`}
                nodeColor={(node: ForceGraphNode) => ENTITY_COLORS[node.type] || ENTITY_COLORS.OTHER}
                nodeRelSize={6}
                nodeVal={(node: ForceGraphNode) => node.size || 1}
                linkLabel={(link: ForceGraphLink) => link.label}
                linkColor={() => "rgba(255,255,255,0.2)"}
                linkWidth={(link: ForceGraphLink) => (link.weight || 1) * 0.5}
                linkDirectionalParticles={2}
                linkDirectionalParticleWidth={2}
                linkDirectionalParticleSpeed={0.005}
                onNodeClick={handleNodeClick}
                backgroundColor="transparent"
                cooldownTicks={100}
                onEngineStop={() => graphRef.current?.zoomToFit(400, 50)}
              />
            ) : (
              <div className="absolute inset-0 flex items-center justify-center">
                <Network className="w-64 h-64 text-primary/10" />
              </div>
            )}

            {/* Zoom Controls */}
            <div className="absolute top-4 left-4 flex flex-col gap-2 z-10">
              <Button variant="secondary" size="icon" className="w-8 h-8 rounded-lg shadow-lg" onClick={handleZoomIn}>
                <ZoomIn className="w-4 h-4" />
              </Button>
              <Button variant="secondary" size="icon" className="w-8 h-8 rounded-lg shadow-lg" onClick={handleZoomOut}>
                <ZoomOut className="w-4 h-4" />
              </Button>
              <Button variant="secondary" size="icon" className="w-8 h-8 rounded-lg shadow-lg" onClick={handleFitView}>
                <Maximize2 className="w-4 h-4" />
              </Button>
            </div>

            {/* Legend */}
            <div className="absolute bottom-6 left-1/2 -translate-x-1/2 px-6 py-3 rounded-2xl bg-background/80 backdrop-blur-md border shadow-2xl flex items-center gap-6 z-10">
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 rounded-full" style={{ backgroundColor: ENTITY_COLORS.CONCEPT }} />
                <span className="text-xs font-medium">Concepts</span>
              </div>
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 rounded-full" style={{ backgroundColor: ENTITY_COLORS.PERSON }} />
                <span className="text-xs font-medium">People</span>
              </div>
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 rounded-full" style={{ backgroundColor: ENTITY_COLORS.ORGANIZATION }} />
                <span className="text-xs font-medium">Organizations</span>
              </div>
              <div className="flex items-center gap-2 border-l pl-6">
                <Activity className="w-4 h-4 text-emerald-500" />
                <span className="text-xs font-bold font-mono">
                  {forceGraphData?.nodes.length || 0} Nodes
                </span>
              </div>
            </div>

            {/* Loading State */}
            {isLoading && (
              <div className="absolute inset-0 flex items-center justify-center bg-background/50 backdrop-blur-sm z-20">
                <div className="text-center space-y-4">
                  <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-background border shadow-xl">
                    <Loader2 className="w-6 h-6 text-primary animate-spin" />
                  </div>
                  <div>
                    <h3 className="font-bold">Loading Knowledge Graph</h3>
                    <p className="text-sm text-muted-foreground">Fetching nodes and relationships...</p>
                  </div>
                </div>
              </div>
            )}

            {/* Error State */}
            {graphError && !isLoading && (
              <div className="absolute inset-0 flex items-center justify-center bg-background/50 backdrop-blur-sm z-20">
                <div className="text-center space-y-4">
                  <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-destructive/10 border border-destructive/20 shadow-xl">
                    <AlertCircle className="w-6 h-6 text-destructive" />
                  </div>
                  <div>
                    <h3 className="font-bold">Failed to Load Graph</h3>
                    <p className="text-sm text-muted-foreground">{graphError}</p>
                  </div>
                  <Button size="sm" onClick={handleRefresh}>
                    Try Again
                  </Button>
                </div>
              </div>
            )}

            {/* Empty State */}
            {!isLoading && !graphError && !hasData && (
              <div className="absolute inset-0 flex items-center justify-center z-20">
                <div className="text-center space-y-4">
                  <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-background border shadow-xl">
                    <Network className="w-6 h-6 text-muted-foreground" />
                  </div>
                  <div>
                    <h3 className="font-bold">No Graph Data</h3>
                    <p className="text-sm text-muted-foreground">
                      Upload and process documents to build your knowledge graph.
                    </p>
                  </div>
                </div>
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
