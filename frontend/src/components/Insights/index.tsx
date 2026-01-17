import { useState, useEffect, useRef, useCallback, useMemo, lazy, Suspense, Component, type ErrorInfo, type ReactNode } from "react"
import ForceGraph2D from "react-force-graph-2d"

// Defensive hack for Three.js WebGPU crash
if (typeof window !== 'undefined' && !('GPUShaderStage' in window)) {
  (window as any).GPUShaderStage = { VERTEX: 1, FRAGMENT: 2, COMPUTE: 4 };
}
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
  X,
  MousePointer2,
  Layers
} from "lucide-react"

// Error Boundary for 3D Graph
class GraphErrorBoundary extends Component<{ children: ReactNode, onFallback: () => void }, { hasError: boolean }> {
  constructor(props: any) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(_: Error) {
    return { hasError: true };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error("3D Graph Error:", error, errorInfo);
    this.props.onFallback();
  }

  render() {
    if (this.state.hasError) return null;
    return this.props.children;
  }
}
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

// Lazy load 3D component to avoid build errors if library is missing
const Insights3D = lazy(() => import("./Insights3D").then(m => ({ default: m.Insights3D })));

// Entity type colors matching backend - Updated for better visibility
const ENTITY_COLORS: Record<string, string> = {
  PERSON: "#F87171",      // Red-400
  ORGANIZATION: "#60A5FA", // Blue-400
  LOCATION: "#34D399",    // Emerald-400
  DATE: "#FBBF24",        // Amber-400
  EVENT: "#A78BFA",       // Violet-400
  CONCEPT: "#F472B6",     // Pink-400
  PRODUCT: "#FB923C",     // Orange-400
  TECHNOLOGY: "#2DD4BF",  // Teal-400
  DOCUMENT: "#94A3B8",    // Slate-400
  CHUNK: "#64748B",       // Slate-500
  OTHER: "#9CA3AF",       // Gray-400
  document: "#94A3B8",
  chunk: "#64748B",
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
  val?: number; // Visual value/size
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
  const [selectedNode, setSelectedNode] = useState<ForceGraphNode | null>(null)
  const [hoverNode, setHoverNode] = useState<ForceGraphNode | null>(null)
  const [forceGraphData, setForceGraphData] = useState<ForceGraphData | null>(null)
  const [viewMode, setViewMode] = useState<"2D" | "3D">("2D")

  const is3DSupported = useMemo(() => {
    try {
      const canvas = document.createElement('canvas');
      return !!(window.WebGLRenderingContext && (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')));
    } catch (e) {
      return false;
    }
  }, []);

  // Fetch graph data
  const { stats, isLoading: statsLoading, refresh: refreshStats } = useGraphStats()
  const { graphData, isLoading: graphLoading, error: graphError, refresh: refreshGraph } = useFullGraph(300) // Increased limit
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

  // Transform and filter graph data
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

    // Calculate node degrees (connections) for sizing
    const nodeDegrees: Record<string, number> = {};
    filteredLinks.forEach(link => {
      const source = typeof link.source === 'object' ? (link.source as any).id : link.source;
      const target = typeof link.target === 'object' ? (link.target as any).id : link.target;
      nodeDegrees[source] = (nodeDegrees[source] || 0) + 1;
      nodeDegrees[target] = (nodeDegrees[target] || 0) + 1;
    });

    setForceGraphData({
      nodes: filteredNodes.map(n => ({ 
        ...n,
        val: Math.max(2, Math.min(10, (nodeDegrees[n.id] || 0) * 0.8 + 2)) // Dynamic size
      })),
      links: filteredLinks.map(l => ({ ...l }))
    })
  }, [graphData, searchResults, activeFilters])

  // Get Neighbors for Highlight
  const highlightedNodes = useMemo(() => {
    const neighbors = new Set<string>();
    if (hoverNode) {
      neighbors.add(hoverNode.id);
      forceGraphData?.links.forEach(link => {
        const sourceId = typeof link.source === 'object' ? (link.source as any).id : link.source;
        const targetId = typeof link.target === 'object' ? (link.target as any).id : link.target;
        if (sourceId === hoverNode.id) neighbors.add(targetId);
        if (targetId === hoverNode.id) neighbors.add(sourceId);
      });
    }
    return neighbors;
  }, [hoverNode, forceGraphData]);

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
  const handleZoomIn = () => graphRef.current?.zoom(graphRef.current.zoom() * 1.5, 400)
  const handleZoomOut = () => graphRef.current?.zoom(graphRef.current.zoom() / 1.5, 400)
  const handleFitView = () => graphRef.current?.zoomToFit(400, 50)

  // Refresh all data
  const handleRefresh = () => {
    refreshStats()
    refreshGraph()
  }

  // Export graph data
  const handleExport = () => {
    if (!forceGraphData) return;
    const dataStr = JSON.stringify(forceGraphData, null, 2);
    const dataUri = 'data:application/json;charset=utf-8,'+ encodeURIComponent(dataStr);
    const linkElement = document.createElement('a');
    linkElement.setAttribute('href', dataUri);
    linkElement.setAttribute('download', 'sage-graph.json');
    linkElement.click();
  }

  // Node click handler
  const handleNodeClick = useCallback((node: ForceGraphNode) => {
    setSelectedNode(node)
    if (graphRef.current && viewMode === "2D") {
      graphRef.current.centerAt(node.x, node.y, 500)
      graphRef.current.zoom(4, 500)
    }
  }, [viewMode])

  // Calculate entity counts
  const entityCounts = forceGraphData?.nodes.reduce((acc, node) => {
    const type = node.type || "OTHER"
    acc[type] = (acc[type] || 0) + 1
    return acc
  }, {} as Record<string, number>) || {}

  const isLoading = statsLoading || graphLoading || searchLoading
  const hasData = forceGraphData && forceGraphData.nodes.length > 0

  return (
    <div className="h-[calc(100vh-8rem)] flex flex-col gap-4">
      {/* Header Toolbar */}
      <div className="flex items-center justify-between px-1">
        <div className="flex items-center gap-4">
          <div>
            <h2 className="text-xl font-bold tracking-tight">Knowledge Graph</h2>
            <div className="text-xs text-muted-foreground flex gap-2">
              <span>{stats?.total_nodes || 0} Entities</span>
              <span>•</span>
              <span>{stats?.total_relationships || 0} Connections</span>
            </div>
          </div>
          
          <div className="h-8 w-px bg-border/50 mx-2" />
          
          <div className="flex items-center gap-2">
             <Input
                placeholder="Search graph..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                className="h-8 w-48 text-xs bg-background/50"
              />
              <Button size="icon" variant="ghost" className="h-8 w-8" onClick={handleSearch} disabled={searchLoading}>
                <Search className="w-4 h-4" />
              </Button>
              {searchQuery && (
                <Button size="icon" variant="ghost" className="h-8 w-8 text-muted-foreground" onClick={clearSearch}>
                  <X className="w-4 h-4" />
                </Button>
              )}
          </div>
        </div>

        <div className="flex gap-2">
          <div className="flex items-center bg-muted/50 rounded-lg p-1 mr-2">
            <Button 
              variant={viewMode === "2D" ? "secondary" : "ghost"} 
              size="sm" 
              className="h-7 text-xs px-3"
              onClick={() => setViewMode("2D")}
            >
              2D
            </Button>
            <Button 
              variant={viewMode === "3D" ? "secondary" : "ghost"} 
              size="sm" 
              className="h-7 text-xs px-3"
              disabled={!is3DSupported}
              onClick={() => setViewMode("3D")}
            >
              3D
            </Button>
          </div>
          <Button variant="outline" size="sm" className="h-8 gap-2" onClick={handleRefresh}>
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            <span className="hidden sm:inline">Refresh</span>
          </Button>
          <Button variant="outline" size="sm" className="h-8 gap-2" onClick={handleExport}>
            <Box className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Export</span>
          </Button>
        </div>
      </div>

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-4 gap-4 min-h-0">
        {/* Main Graph View */}
        <Card className="lg:col-span-3 border-none bg-black/5 dark:bg-black/20 shadow-inner overflow-hidden relative flex flex-col">
          <div ref={containerRef} className="flex-1 w-full h-full">
            {viewMode === "2D" ? (
              hasData ? (
                <ForceGraph2D
                  ref={graphRef}
                  graphData={forceGraphData}
                  width={dimensions.width}
                  height={dimensions.height}
                  nodeLabel={() => ""}
                  nodeRelSize={6}
                  
                  // Styling
                  backgroundColor="transparent"
                  linkColor={() => "rgba(100, 116, 139, 0.4)"} // Higher contrast links
                  linkWidth={(link: any) => highlightedNodes.has(link.source.id) && highlightedNodes.has(link.target.id) ? 2 : 1}
                  linkDirectionalParticles={2}
                  linkDirectionalParticleWidth={3}
                  linkDirectionalParticleColor={() => "#60A5FA"}
                  
                  // Custom Node Rendering
                  nodeCanvasObject={(node: any, ctx, globalScale) => {
                    const isHover = node === hoverNode;
                    const isSelected = node === selectedNode;
                    const isNeighbor = highlightedNodes.has(node.id);
                    const shouldHighlight = isHover || isSelected || (hoverNode && isNeighbor);
                    const shouldDim = hoverNode && !shouldHighlight;

                    const label = node.label;
                    const fontSize = 12/globalScale;
                    const radius = node.val ? node.val : 4;
                    const color = ENTITY_COLORS[node.type] || ENTITY_COLORS.OTHER;
                    
                    // Glow effect for highlighted nodes
                    if (shouldHighlight) {
                      ctx.shadowColor = color;
                      ctx.shadowBlur = 15;
                    } else {
                      ctx.shadowBlur = 0;
                    }
                    
                    // Draw Node Circle
                    ctx.beginPath();
                    ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI, false);
                    ctx.fillStyle = shouldDim ? '#1e293b' : color; // Slate-800 for dimmed
                    ctx.fill();
                    
                    // Reset shadow
                    ctx.shadowBlur = 0;
                    
                    // Draw Border (White ring)
                    ctx.strokeStyle = shouldHighlight ? '#fff' : 'rgba(255,255,255,0.4)';
                    ctx.lineWidth = (shouldHighlight ? 2 : 1) / globalScale;
                    ctx.stroke();

                    // Selected indicator (extra ring)
                    if (isSelected) {
                      ctx.beginPath();
                      ctx.arc(node.x, node.y, radius * 1.5, 0, 2 * Math.PI, false);
                      ctx.strokeStyle = 'rgba(255, 255, 255, 0.3)';
                      ctx.lineWidth = 1 / globalScale;
                      ctx.stroke();
                    }

                    // Label Rendering
                    const isImportant = (node.val || 0) > 4;
                    const showLabel = shouldHighlight || globalScale > 2.5 || (isImportant && globalScale > 1.2);

                    if (showLabel) { 
                      ctx.font = `${shouldHighlight ? '600' : '500'} ${fontSize}px Inter, system-ui, sans-serif`;
                      const textWidth = ctx.measureText(label).width;
                      const bckgDimensions = [textWidth, fontSize].map(n => n + fontSize * 0.8); // More padding

                      const labelX = node.x;
                      const labelY = node.y + radius + fontSize/2 + 2;
                      
                      // Draw Rounded Rectangle (Pill shape)
                      ctx.fillStyle = 'rgba(15, 23, 42, 0.85)'; // Slate-900 with opacity
                      const x = labelX - bckgDimensions[0] / 2;
                      const y = labelY - bckgDimensions[1] / 2;
                      const w = bckgDimensions[0];
                      const h = bckgDimensions[1];
                      const r = 4; // Border radius

                      ctx.beginPath();
                      ctx.moveTo(x + r, y);
                      ctx.lineTo(x + w - r, y);
                      ctx.quadraticCurveTo(x + w, y, x + w, y + r);
                      ctx.lineTo(x + w, y + h - r);
                      ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
                      ctx.lineTo(x + r, y + h);
                      ctx.quadraticCurveTo(x, y + h, x, y + h - r);
                      ctx.lineTo(x, y + r);
                      ctx.quadraticCurveTo(x, y, x + r, y);
                      ctx.closePath();
                      ctx.fill();
                      
                      // Draw Text
                      ctx.textAlign = 'center';
                      ctx.textBaseline = 'middle';
                      ctx.fillStyle = '#fff';
                      ctx.fillText(label, labelX, labelY);
                    }
                  }}
                  
                  // Interaction
                  onNodeClick={handleNodeClick}
                  onNodeHover={(node: any) => {
                    setHoverNode(node || null);
                    containerRef.current!.style.cursor = node ? 'pointer' : 'default';
                  }}
                  cooldownTicks={100}
                  onEngineStop={() => graphRef.current?.zoomToFit(400, 50)}
                  d3Force={(d3: any) => {
                    if (graphRef.current) {
                      graphRef.current.d3Force('charge').strength(-300); // Stronger repulsion to reduce overlap
                      graphRef.current.d3Force('link').distance(70);     // Longer links
                    }
                  }}
                />
              ) : (
                <div className="absolute inset-0 flex items-center justify-center flex-col gap-4 text-muted-foreground/50">
                  <Network className="w-24 h-24" />
                  <p>No graph data to visualize</p>
                </div>
              )
            ) : (
              <Suspense fallback={
                <div className="absolute inset-0 flex items-center justify-center flex-col gap-4">
                  <Loader2 className="w-8 h-8 animate-spin text-primary" />
                  <p className="text-sm text-muted-foreground">Initializing 3D Space...</p>
                </div>
              }>
                <GraphErrorBoundary onFallback={() => setViewMode("2D")}>
                  <Insights3D />
                </GraphErrorBoundary>
              </Suspense>
            )}
          </div>

          {/* Graph Controls Overlay */}
          {viewMode === "2D" && (
            <div className="absolute bottom-4 right-4 flex flex-col gap-2">
               <Button size="icon" variant="secondary" className="h-8 w-8 rounded-full shadow-lg opacity-80 hover:opacity-100" onClick={handleZoomIn}>
                  <ZoomIn className="w-4 h-4" />
               </Button>
               <Button size="icon" variant="secondary" className="h-8 w-8 rounded-full shadow-lg opacity-80 hover:opacity-100" onClick={handleZoomOut}>
                  <ZoomOut className="w-4 h-4" />
               </Button>
               <Button size="icon" variant="secondary" className="h-8 w-8 rounded-full shadow-lg opacity-80 hover:opacity-100" onClick={handleFitView}>
                  <Maximize2 className="w-4 h-4" />
               </Button>
            </div>
          )}

          {/* Legend Overlay */}
          <div className="absolute bottom-4 left-4 bg-background/90 backdrop-blur px-3 py-2 rounded-lg border shadow-sm text-xs space-y-1.5 max-w-[200px]">
             <div className="font-semibold mb-1 opacity-70">Entity Types</div>
             {Object.entries(ENTITY_COLORS).slice(0, 6).map(([type, color]) => (
                <div key={type} className="flex items-center gap-2">
                   <div className="w-2 h-2 rounded-full" style={{ backgroundColor: color }} />
                   <span className="capitalize">{type.toLowerCase()}</span>
                </div>
             ))}
          </div>
        </Card>


        {/* Sidebar */}
        <div className="flex flex-col gap-4 min-h-0 overflow-y-auto pr-1">
          {selectedNode ? (
            <Card className="border-none bg-sidebar-accent/30 shadow-none animate-in slide-in-from-right-4 duration-200">
              <CardHeader className="pb-2 flex flex-row items-center justify-between sticky top-0 bg-sidebar-accent/30 backdrop-blur z-10">
                <div className="flex items-center gap-2">
                   <MousePointer2 className="w-4 h-4 text-primary" />
                   <CardTitle className="text-sm font-semibold">Selected Entity</CardTitle>
                </div>
                <Button size="icon" variant="ghost" className="h-6 w-6" onClick={() => setSelectedNode(null)}>
                  <X className="w-3.5 h-3.5" />
                </Button>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <h3 className="text-lg font-bold leading-tight">{selectedNode.label}</h3>
                  <Badge className="mt-2" style={{ backgroundColor: ENTITY_COLORS[selectedNode.type] || ENTITY_COLORS.OTHER }}>
                    {selectedNode.type}
                  </Badge>
                </div>
                
                {selectedNode.metadata?.description && (
                  <div className="space-y-2">
                    <div className="text-xs font-semibold uppercase text-muted-foreground tracking-wider">Description</div>
                    <div className="text-xs bg-background/50 p-3 rounded-lg border border-border/50 leading-relaxed italic text-muted-foreground">
                      {selectedNode.metadata.description}
                    </div>
                  </div>
                )}

                {selectedNode.metadata?.content && (
                  <div className="space-y-2">
                    <div className="text-xs font-semibold uppercase text-muted-foreground tracking-wider">Content Preview</div>
                    <div className="text-xs bg-background/50 p-3 rounded-lg border border-border/50 max-h-60 overflow-y-auto whitespace-pre-wrap leading-relaxed font-mono">
                      {selectedNode.metadata.content}
                    </div>
                  </div>
                )}
                
                {selectedNode.metadata && Object.keys(selectedNode.metadata).length > 0 && (
                  <div className="space-y-2">
                    <div className="text-xs font-semibold uppercase text-muted-foreground tracking-wider">Properties</div>
                    <div className="grid gap-2 text-xs bg-background/50 p-3 rounded-lg border border-border/50">
                      {Object.entries(selectedNode.metadata)
                        .filter(([key, val]) => key !== "content" && key !== "preview" && key !== "description" && val !== null && val !== undefined && val !== "")
                        .map(([key, value]) => (
                        <div key={key} className="grid grid-cols-[1fr,2fr] gap-2">
                          <span className="font-medium text-muted-foreground truncate capitalize" title={key}>{key.replace('_', ' ')}:</span>
                          <span className="break-words">
                            {Array.isArray(value) ? value.join(", ") : String(value)}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="flex gap-2 pt-2">
                   <Button size="sm" className="w-full" variant="secondary" onClick={() => {
                      setSearchQuery(selectedNode.label);
                      handleSearch();
                   }}>
                      <Search className="w-3.5 h-3.5 mr-2" />
                      Find Similar
                   </Button>
                </div>
              </CardContent>
            </Card>
          ) : (
            <Card className="border-none bg-sidebar-accent/30 shadow-none">
               <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-semibold">Filters</CardTitle>
               </CardHeader>
               <CardContent>
                  <div className="flex flex-wrap gap-1.5">
                    {ENTITY_TYPES.map(type => (
                      <Badge 
                        key={type} 
                        variant={activeFilters.includes(type) ? "default" : "outline"}
                        className="cursor-pointer hover:bg-primary/20 transition-colors text-[10px] py-0.5"
                        style={{
                          borderColor: activeFilters.includes(type) ? 'transparent' : ENTITY_COLORS[type],
                          backgroundColor: activeFilters.includes(type) ? ENTITY_COLORS[type] : undefined,
                          color: activeFilters.includes(type) ? "#000" : undefined
                        }}
                        onClick={() => toggleFilter(type)}
                      >
                        {type.toLowerCase()}
                        {entityCounts[type] ? ` ${entityCounts[type]}` : ''}
                      </Badge>
                    ))}
                  </div>
                  {activeFilters.length > 0 && (
                    <Button 
                      size="sm" 
                      variant="ghost" 
                      className="w-full text-xs mt-3 h-7"
                      onClick={() => setActiveFilters([])}
                    >
                      Reset Filters
                    </Button>
                  )}
               </CardContent>
            </Card>
          )}

          <Card className="border-none bg-sidebar-accent/30 shadow-none flex-1">
             <CardHeader className="pb-2">
                <CardTitle className="text-sm font-semibold">Graph Metrics</CardTitle>
             </CardHeader>
             <CardContent className="space-y-4">
                <div className="grid grid-cols-2 gap-3">
                   <div className="bg-background/50 p-3 rounded-lg border border-border/50 text-center">
                      <div className="text-2xl font-bold font-mono">{stats?.total_nodes || 0}</div>
                      <div className="text-[10px] text-muted-foreground uppercase">Nodes</div>
                   </div>
                   <div className="bg-background/50 p-3 rounded-lg border border-border/50 text-center">
                      <div className="text-2xl font-bold font-mono">{stats?.total_relationships || 0}</div>
                      <div className="text-[10px] text-muted-foreground uppercase">Edges</div>
                   </div>
                </div>
                
                {stats?.node_counts && (
                   <div className="space-y-2">
                      <div className="text-xs font-semibold uppercase text-muted-foreground tracking-wider">Top Entities</div>
                      {Object.entries(stats.node_counts)
                         .sort(([,a], [,b]) => (b as number) - (a as number))
                         .slice(0, 5)
                         .map(([key, value]) => (
                         <div key={key} className="flex justify-between text-xs py-1 border-b border-border/30 last:border-0">
                            <span>{key}</span>
                            <span className="font-mono text-muted-foreground">{(value as number).toLocaleString()}</span>
                         </div>
                      ))}
                   </div>
                )}
             </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}
