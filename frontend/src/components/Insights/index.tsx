import { useState, useEffect, useRef, useCallback, useMemo, lazy, Suspense, Component, type ErrorInfo, type ReactNode } from "react"
import ForceGraph2D from "react-force-graph-2d"
import { AnimatePresence, motion } from "framer-motion"

// Defensive hack for Three.js WebGPU crash
if (typeof window !== 'undefined' && !('GPUShaderStage' in window)) {
  (window as any).GPUShaderStage = { VERTEX: 1, FRAGMENT: 2, COMPUTE: 4 };
}
import { 
  Network, 
  ZoomIn, 
  ZoomOut, 
  Maximize2, 
  Search,
  RefreshCw,
  Loader2,
  X,
  MousePointer2,
  Download,
  Filter,
  Sparkles,
  Target,
  Link2,
  RotateCcw,
  ChevronLeft,
  ChevronRight,
  Info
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
import { cn } from "@/lib/utils"
import { 
  useGraphStats, 
  useFullGraph, 
  useGraphSearch,
  type GraphNode
} from "@/hooks/useAPI"

// Lazy load 3D component to avoid build errors if library is missing
const Insights3D = lazy(() => import("./Insights3D").then(m => ({ default: m.Insights3D })));

// Entity type colors - Improved palette with better contrast
const ENTITY_COLORS: Record<string, { bg: string; text: string; glow: string }> = {
  PERSON: { bg: "#F87171", text: "#FEF2F2", glow: "rgba(248, 113, 113, 0.4)" },
  ORGANIZATION: { bg: "#60A5FA", text: "#EFF6FF", glow: "rgba(96, 165, 250, 0.4)" },
  LOCATION: { bg: "#34D399", text: "#ECFDF5", glow: "rgba(52, 211, 153, 0.4)" },
  DATE: { bg: "#FBBF24", text: "#FFFBEB", glow: "rgba(251, 191, 36, 0.4)" },
  EVENT: { bg: "#A78BFA", text: "#F5F3FF", glow: "rgba(167, 139, 250, 0.4)" },
  CONCEPT: { bg: "#F472B6", text: "#FDF2F8", glow: "rgba(244, 114, 182, 0.4)" },
  PRODUCT: { bg: "#FB923C", text: "#FFF7ED", glow: "rgba(251, 146, 60, 0.4)" },
  TECHNOLOGY: { bg: "#2DD4BF", text: "#F0FDFA", glow: "rgba(45, 212, 191, 0.4)" },
  DOCUMENT: { bg: "#94A3B8", text: "#F8FAFC", glow: "rgba(148, 163, 184, 0.3)" },
  CHUNK: { bg: "#64748B", text: "#F1F5F9", glow: "rgba(100, 116, 139, 0.3)" },
  OTHER: { bg: "#9CA3AF", text: "#F9FAFB", glow: "rgba(156, 163, 175, 0.3)" },
  document: { bg: "#94A3B8", text: "#F8FAFC", glow: "rgba(148, 163, 184, 0.3)" },
  chunk: { bg: "#64748B", text: "#F1F5F9", glow: "rgba(100, 116, 139, 0.3)" },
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
  val?: number;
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
  const [showFilters, setShowFilters] = useState(false)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)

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
  const { graphData, isLoading: graphLoading, refresh: refreshGraph } = useFullGraph(300)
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

  // Configure d3 forces after graph mounts
  useEffect(() => {
    if (graphRef.current && forceGraphData) {
      const fg = graphRef.current
      if (fg.d3Force) {
        fg.d3Force('charge')?.strength(-350)
        fg.d3Force('link')?.distance(80)
      }
    }
  }, [forceGraphData])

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
        val: Math.max(3, Math.min(12, (nodeDegrees[n.id] || 0) * 0.8 + 3))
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
  const handleResetView = () => {
    graphRef.current?.zoomToFit(400, 50)
    graphRef.current?.centerAt(0, 0, 400)
  }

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
    setSidebarCollapsed(false) // Open sidebar when node is clicked
    if (graphRef.current && viewMode === "2D") {
      graphRef.current.centerAt(node.x, node.y, 500)
      graphRef.current.zoom(4, 500)
    }
  }, [viewMode])

  // Keyboard shortcuts
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (document.activeElement?.tagName === 'INPUT') return;
      
      switch(e.key) {
        case '=':
        case '+': handleZoomIn(); break;
        case '-': handleZoomOut(); break;
        case 'r': handleResetView(); break;
        case 'f': handleFitView(); break;
      }
    }
    
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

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
      <div className="flex items-center justify-between gap-4 flex-wrap bg-background/50 backdrop-blur-md sticky top-0 z-10 p-2 rounded-xl border border-border/40 shadow-sm">
        <div className="flex items-center gap-4 pl-2">
          <div className="flex items-center gap-3">
            <motion.div 
              whileHover={{ rotate: 180, scale: 1.1 }}
              transition={{ duration: 0.5 }}
              className="relative cursor-pointer"
            >
              <div className="absolute inset-0 bg-primary/20 rounded-xl blur-lg" />
              <div className="relative p-2.5 rounded-xl bg-gradient-to-br from-primary/20 to-primary/5 border border-primary/20">
                <Network className="w-5 h-5 text-primary" />
              </div>
            </motion.div>
            <div>
              <h2 className="text-lg font-bold tracking-tight">Knowledge Graph</h2>
              <div className="text-xs text-muted-foreground flex items-center gap-2">
                <span className="flex items-center gap-1.5 bg-muted/50 px-2 py-0.5 rounded-md border border-border/20">
                  <Target className="w-3 h-3 text-primary/70" />
                  {stats?.total_nodes?.toLocaleString() || 0} nodes
                </span>
                <span className="flex items-center gap-1.5 bg-muted/50 px-2 py-0.5 rounded-md border border-border/20">
                  <Link2 className="w-3 h-3 text-blue-500/70" />
                  {stats?.total_relationships?.toLocaleString() || 0} edges
                </span>
              </div>
            </div>
          </div>
          
          <div className="h-8 w-px bg-border/50 mx-1 hidden md:block" />
          
          {/* Search */}
          <div className="flex items-center gap-2">
            <div className="relative group">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground group-focus-within:text-primary transition-colors" />
              <Input
                placeholder="Search entities..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                className="h-9 w-48 pl-9 text-sm bg-background/50 border-border/50 focus-visible:ring-primary/30 transition-all focus-visible:w-64"
              />
              {searchQuery && (
                <Button 
                  size="icon" 
                  variant="ghost" 
                  className="absolute right-1 top-1/2 -translate-y-1/2 h-6 w-6 text-muted-foreground hover:text-foreground"
                  onClick={clearSearch}
                >
                  <X className="w-3.5 h-3.5" />
                </Button>
              )}
            </div>
            <Button 
              size="sm" 
              variant="secondary" 
              className="h-9 px-3 hover:bg-primary/10 hover:text-primary transition-colors" 
              onClick={handleSearch} 
              disabled={searchLoading || !searchQuery.trim()}
            >
              {searchLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
            </Button>
          </div>
        </div>

        <div className="flex items-center gap-2 pr-1">
          {/* View Mode Toggle */}
          <div className="flex items-center bg-muted/50 rounded-lg p-1 border border-border/30">
            <Button 
              variant={viewMode === "2D" ? "secondary" : "ghost"} 
              size="sm" 
              className={cn(
                "h-7 text-xs px-3 transition-all",
                viewMode === "2D" && "shadow-sm bg-background"
              )}
              onClick={() => setViewMode("2D")}
            >
              2D
            </Button>
            <Button 
              variant={viewMode === "3D" ? "secondary" : "ghost"} 
              size="sm" 
              className={cn(
                "h-7 text-xs px-3 transition-all",
                viewMode === "3D" && "shadow-sm bg-background"
              )}
              disabled={!is3DSupported}
              onClick={() => setViewMode("3D")}
            >
              3D
            </Button>
          </div>
          
          <div className="h-6 w-px bg-border/50" />
          
          {/* Filter Toggle */}
          <Button 
            variant={showFilters || activeFilters.length > 0 ? "secondary" : "outline"} 
            size="sm" 
            className={cn("h-9 gap-2 transition-all", (showFilters || activeFilters.length > 0) && "bg-primary/10 text-primary border-primary/20")}
            onClick={() => setShowFilters(!showFilters)}
          >
            <Filter className="w-4 h-4" />
            <span className="hidden sm:inline">Filters</span>
            {activeFilters.length > 0 && (
              <Badge className="h-5 px-1.5 text-[10px] ml-1 bg-primary text-primary-foreground">{activeFilters.length}</Badge>
            )}
          </Button>
          
          <Button variant="outline" size="sm" className="h-9 gap-2 hover:bg-muted/80" onClick={handleRefresh}>
            <RefreshCw className={cn("w-4 h-4", isLoading && "animate-spin")} />
            <span className="hidden sm:inline">Refresh</span>
          </Button>
          
          <Button variant="outline" size="sm" className="h-9 gap-2 hover:bg-muted/80" onClick={handleExport}>
            <Download className="w-4 h-4" />
            <span className="hidden sm:inline">Export</span>
          </Button>

           <Button 
              variant="outline" 
              size="icon" 
              className="h-9 w-9 lg:hidden" 
              onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
            >
              {sidebarCollapsed ? <ChevronLeft className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
            </Button>
        </div>
      </div>

      {/* Filter Bar - Collapsible */}
      <AnimatePresence>
        {showFilters && (
          <motion.div 
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden"
          >
            <div className="flex items-center gap-3 p-3 bg-muted/30 rounded-lg border border-border/30 mb-2">
              <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider">Filter by type:</span>
              <div className="flex flex-wrap gap-1.5">
                {ENTITY_TYPES.map(type => {
                  const colors = ENTITY_COLORS[type] || ENTITY_COLORS.OTHER
                  const isActive = activeFilters.includes(type)
                  const count = entityCounts[type] || 0
                  
                  return (
                    <motion.div whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} key={type}>
                      <Badge 
                        variant={isActive ? "default" : "outline"}
                        className={cn(
                          "cursor-pointer transition-all duration-200 text-[11px] py-0.5 gap-1.5",
                          isActive && "shadow-sm ring-1 ring-offset-1 ring-transparent"
                        )}
                        style={{
                          borderColor: isActive ? 'transparent' : colors.bg,
                          backgroundColor: isActive ? colors.bg : 'transparent',
                          color: isActive ? colors.text : undefined
                        }}
                        onClick={() => toggleFilter(type)}
                      >
                        <span 
                          className="w-2 h-2 rounded-full shadow-sm" 
                          style={{ backgroundColor: isActive ? colors.text : colors.bg }} 
                        />
                        {type.toLowerCase()}
                        {count > 0 && <span className="opacity-70">{count}</span>}
                      </Badge>
                    </motion.div>
                  )
                })}
              </div>
              {activeFilters.length > 0 && (
                <Button 
                  size="sm" 
                  variant="ghost" 
                  className="h-6 text-xs ml-auto hover:text-destructive"
                  onClick={() => setActiveFilters([])}
                >
                  Clear all
                </Button>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="flex-1 flex gap-4 min-h-0 relative">
        {/* Main Graph View */}
        <motion.div 
          className={cn(
            "flex-1 border-border/30 bg-gradient-to-br from-background to-muted/20 shadow-lg overflow-hidden relative flex flex-col rounded-xl border transition-all duration-300",
            sidebarCollapsed ? "w-full" : "w-full lg:w-3/4" // Adjust width based on sidebar
          )}
          layout
        >
          <div ref={containerRef} className="flex-1 w-full h-full relative">
            {isLoading && !hasData && (
              <div className="absolute inset-0 flex items-center justify-center flex-col gap-4 bg-background/80 backdrop-blur-sm z-10 transition-opacity duration-500">
                <div className="relative">
                  <div className="absolute inset-0 bg-primary/20 rounded-full blur-xl animate-pulse" />
                  <Loader2 className="w-10 h-10 animate-spin text-primary relative" />
                </div>
                <p className="text-sm text-muted-foreground animate-pulse">Loading knowledge graph...</p>
              </div>
            )}
            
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
                  linkColor={() => "rgba(100, 116, 139, 0.25)"}
                  linkWidth={(link: any) => highlightedNodes.has(link.source.id) && highlightedNodes.has(link.target.id) ? 2.5 : 1}
                  linkDirectionalParticles={2}
                  linkDirectionalParticleWidth={2.5}
                  linkDirectionalParticleColor={() => "#60A5FA"}
                  linkDirectionalParticleSpeed={0.005}
                  
                  // Custom Node Rendering
                  nodeCanvasObject={(node: any, ctx, globalScale) => {
                    if (!Number.isFinite(node.x) || !Number.isFinite(node.y)) {
                      return;
                    }
                    const isHover = node === hoverNode;
                    const isSelected = node === selectedNode;
                    const isNeighbor = highlightedNodes.has(node.id);
                    const shouldHighlight = isHover || isSelected || (hoverNode && isNeighbor);
                    const shouldDim = hoverNode && !shouldHighlight;

                    const label = node.label;
                    const fontSize = 11/globalScale;
                    const radius = node.val ? node.val : 5;
                    const colors = ENTITY_COLORS[node.type] || ENTITY_COLORS.OTHER;
                    
                    // Glow effect for highlighted nodes
                    if (shouldHighlight) {
                      ctx.shadowColor = colors.glow;
                      ctx.shadowBlur = 20;
                    } else {
                      ctx.shadowBlur = 0;
                    }
                    
                    // Draw outer glow ring for selected
                    if (isSelected) {
                      ctx.beginPath();
                      ctx.arc(node.x, node.y, radius * 1.8, 0, 2 * Math.PI, false);
                      ctx.strokeStyle = colors.bg;
                      ctx.globalAlpha = 0.3;
                      ctx.lineWidth = 3 / globalScale;
                      ctx.stroke();
                      ctx.globalAlpha = 1;
                    }
                    
                    // Draw Node Circle with gradient effect
                    ctx.beginPath();
                    ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI, false);
                    
                    if (shouldDim) {
                      ctx.fillStyle = 'rgba(30, 41, 59, 0.5)';
                    } else {
                      // Create radial gradient for depth
                      const gradient = ctx.createRadialGradient(
                        node.x - radius * 0.3, 
                        node.y - radius * 0.3, 
                        0,
                        node.x, 
                        node.y, 
                        radius
                      );
                      gradient.addColorStop(0, colors.bg);
                      gradient.addColorStop(1, colors.bg + 'CC');
                      ctx.fillStyle = gradient;
                    }
                    ctx.fill();
                    
                    // Reset shadow
                    ctx.shadowBlur = 0;
                    
                    // Draw Border
                    ctx.strokeStyle = shouldHighlight ? '#fff' : 'rgba(255,255,255,0.3)';
                    ctx.lineWidth = (shouldHighlight ? 2 : 1) / globalScale;
                    ctx.stroke();

                    // Label Rendering
                    const isImportant = (node.val || 0) > 5;
                    const showLabel = shouldHighlight || globalScale > 2 || (isImportant && globalScale > 1);

                    if (showLabel) { 
                      ctx.font = `${shouldHighlight ? '600' : '500'} ${fontSize}px Inter, system-ui, sans-serif`;
                      const textWidth = ctx.measureText(label).width;
                      const padding = fontSize * 0.6;
                      const bckgDimensions = [textWidth + padding * 2, fontSize + padding];

                      const labelX = node.x;
                      const labelY = node.y + radius + fontSize/2 + 4/globalScale;
                      
                      // Draw Rounded Rectangle Background
                      const x = labelX - bckgDimensions[0] / 2;
                      const y = labelY - bckgDimensions[1] / 2;
                      const w = bckgDimensions[0];
                      const h = bckgDimensions[1];
                      const r = 4/globalScale;

                      ctx.fillStyle = 'rgba(15, 23, 42, 0.9)';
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
                      
                      // Border
                      ctx.strokeStyle = 'rgba(255,255,255,0.1)';
                      ctx.lineWidth = 1/globalScale;
                      ctx.stroke();
                      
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
                    if (containerRef.current) {
                      containerRef.current.style.cursor = node ? 'pointer' : 'default';
                    }
                  }}
                  cooldownTicks={100}
                  onEngineStop={() => graphRef.current?.zoomToFit(400, 50)}
                />
              ) : (
                <div className="absolute inset-0 flex items-center justify-center flex-col gap-4 text-muted-foreground/50">
                  <div className="relative">
                    <div className="absolute inset-0 bg-muted rounded-full blur-xl opacity-30 animate-pulse" />
                    <div className="relative p-6 rounded-full bg-muted/30 border border-border/30">
                      <Network className="w-16 h-16" />
                    </div>
                  </div>
                  <div className="text-center">
                    <p className="font-medium">No graph data to visualize</p>
                    <p className="text-sm mt-1">Upload documents to build your knowledge graph</p>
                  </div>
                </div>
              )
            ) : (
              <Suspense fallback={
                <div className="absolute inset-0 flex items-center justify-center flex-col gap-4">
                  <div className="relative">
                    <div className="absolute inset-0 bg-primary/20 rounded-full blur-xl animate-pulse" />
                    <Loader2 className="w-10 h-10 animate-spin text-primary relative" />
                  </div>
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
          {viewMode === "2D" && hasData && (
            <motion.div 
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              className="absolute bottom-4 right-4 flex flex-col gap-2"
            >
              {[
                { icon: ZoomIn, action: handleZoomIn, label: "Zoom In" },
                { icon: ZoomOut, action: handleZoomOut, label: "Zoom Out" },
                { icon: Maximize2, action: handleFitView, label: "Fit View" },
                { icon: RotateCcw, action: handleResetView, label: "Reset" }
              ].map(({ icon: Icon, action, label }) => (
                <Button 
                  key={label}
                  size="icon" 
                  variant="secondary" 
                  className="h-9 w-9 rounded-full shadow-lg border border-border/30 backdrop-blur-md hover:scale-110 transition-transform bg-background/80" 
                  onClick={action}
                  title={label}
                >
                  <Icon className="w-4 h-4" />
                </Button>
              ))}
            </motion.div>
          )}

          {/* Legend Overlay */}
          {hasData && (
            <motion.div 
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              className="absolute bottom-4 left-4 bg-background/90 backdrop-blur-md px-4 py-3 rounded-xl border border-border/30 shadow-lg text-xs max-w-[220px]"
            >
              <div className="font-semibold mb-2 flex items-center gap-2 text-muted-foreground uppercase tracking-wider text-[10px]">
                <Sparkles className="w-3.5 h-3.5 text-primary" />
                Entity Types
              </div>
              <div className="grid grid-cols-2 gap-x-4 gap-y-1.5">
                {Object.entries(ENTITY_COLORS).slice(0, 8).map(([type, colors]) => (
                  <div key={type} className="flex items-center gap-2">
                    <span 
                      className="w-2.5 h-2.5 rounded-full shadow-sm" 
                      style={{ backgroundColor: colors.bg }} 
                    />
                    <span className="capitalize text-muted-foreground">{type.toLowerCase()}</span>
                  </div>
                ))}
              </div>
            </motion.div>
          )}
        </motion.div>


        {/* Sidebar */}
        <AnimatePresence mode="wait">
          {!sidebarCollapsed && (
            <motion.div 
              initial={{ width: 0, opacity: 0 }}
              animate={{ width: "25%", opacity: 1 }}
              exit={{ width: 0, opacity: 0 }}
              className="flex flex-col gap-4 min-w-[300px] overflow-y-auto pr-1 hidden lg:flex"
            >
              {selectedNode ? (
                <motion.div
                  key="selected-node"
                  initial={{ opacity: 0, x: 20 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: 20 }}
                >
                  <Card className="border-border/30 bg-gradient-to-br from-background to-muted/20 shadow-lg backdrop-blur-sm">
                    <CardHeader className="pb-3 flex flex-row items-center justify-between sticky top-0 bg-background/95 backdrop-blur z-10 border-b border-border/30 rounded-t-xl">
                      <div className="flex items-center gap-2">
                        <div 
                          className="p-1.5 rounded-lg shadow-sm"
                          style={{ backgroundColor: (ENTITY_COLORS[selectedNode.type] || ENTITY_COLORS.OTHER).bg + '20' }}
                        >
                          <MousePointer2 className="w-4 h-4" style={{ color: (ENTITY_COLORS[selectedNode.type] || ENTITY_COLORS.OTHER).bg }} />
                        </div>
                        <CardTitle className="text-sm font-semibold">Selected Entity</CardTitle>
                      </div>
                      <Button size="icon" variant="ghost" className="h-7 w-7 hover:bg-muted" onClick={() => setSelectedNode(null)}>
                        <X className="w-4 h-4" />
                      </Button>
                    </CardHeader>
                    <CardContent className="space-y-4 pt-4">
                      <div>
                        <h3 className="text-lg font-bold leading-tight">{selectedNode.label}</h3>
                        <Badge 
                          className="mt-2 shadow-sm border-0" 
                          style={{ 
                            backgroundColor: (ENTITY_COLORS[selectedNode.type] || ENTITY_COLORS.OTHER).bg,
                            color: (ENTITY_COLORS[selectedNode.type] || ENTITY_COLORS.OTHER).text
                          }}
                        >
                          {selectedNode.type}
                        </Badge>
                      </div>
                      
                      {selectedNode.metadata?.description && (
                        <div className="space-y-2">
                          <div className="text-[10px] font-semibold uppercase text-muted-foreground tracking-wider">Description</div>
                          <div className="text-xs bg-muted/50 p-3 rounded-lg border border-border/30 leading-relaxed italic text-muted-foreground relative overflow-hidden group">
                             <div className="absolute inset-0 bg-gradient-to-b from-transparent to-muted/10 pointer-events-none" />
                            {selectedNode.metadata.description}
                          </div>
                        </div>
                      )}

                      {selectedNode.metadata?.content && (
                        <div className="space-y-2">
                          <div className="text-[10px] font-semibold uppercase text-muted-foreground tracking-wider">Content Preview</div>
                          <div className="text-xs bg-muted/50 p-3 rounded-lg border border-border/30 max-h-60 overflow-y-auto whitespace-pre-wrap leading-relaxed font-mono custom-scrollbar">
                            {selectedNode.metadata.content}
                          </div>
                        </div>
                      )}
                      
                      {selectedNode.metadata && Object.keys(selectedNode.metadata).length > 0 && (
                        <div className="space-y-2">
                          <div className="text-[10px] font-semibold uppercase text-muted-foreground tracking-wider">Properties</div>
                          <div className="grid gap-2 text-xs bg-muted/50 p-3 rounded-lg border border-border/30">
                            {Object.entries(selectedNode.metadata)
                              .filter(([key, val]) => key !== "content" && key !== "preview" && key !== "description" && val !== null && val !== undefined && val !== "")
                              .map(([key, value]) => (
                              <div key={key} className="grid grid-cols-[1fr,2fr] gap-2 border-b border-border/10 last:border-0 pb-1 last:pb-0">
                                <span className="font-medium text-muted-foreground truncate capitalize" title={key}>{key.replace('_', ' ')}:</span>
                                <span className="break-words font-mono text-foreground/80">
                                  {Array.isArray(value) ? value.join(", ") : String(value)}
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      <div className="flex gap-2 pt-2">
                        <Button size="sm" className="w-full gap-2 shadow-sm" variant="secondary" onClick={() => {
                          setSearchQuery(selectedNode.label);
                          handleSearch();
                        }}>
                          <Search className="w-3.5 h-3.5" />
                          Find Similar
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                </motion.div>
              ) : (
                <motion.div
                   key="filters"
                   initial={{ opacity: 0, y: 20 }}
                   animate={{ opacity: 1, y: 0 }}
                >
                  <Card className="border-border/30 bg-gradient-to-br from-background to-muted/20 shadow-lg backdrop-blur-sm mb-4">
                    <CardHeader className="pb-3 border-b border-border/30">
                      <CardTitle className="text-sm font-semibold flex items-center gap-2">
                        <Filter className="w-4 h-4 text-primary" />
                        Quick Filters
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="pt-4">
                      <div className="flex flex-wrap gap-2">
                        {ENTITY_TYPES.map(type => {
                          const colors = ENTITY_COLORS[type] || ENTITY_COLORS.OTHER
                          const isActive = activeFilters.includes(type)
                          const count = entityCounts[type] || 0
                          
                          return (
                            <motion.div whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} key={type}>
                              <Badge 
                                variant={isActive ? "default" : "outline"}
                                className={cn(
                                  "cursor-pointer transition-all duration-200 text-[10px] py-1 gap-1.5",
                                  "hover:shadow-md"
                                )}
                                style={{
                                  borderColor: isActive ? 'transparent' : colors.bg + '60',
                                  backgroundColor: isActive ? colors.bg : undefined,
                                  color: isActive ? colors.text : undefined
                                }}
                                onClick={() => toggleFilter(type)}
                              >
                                {type.toLowerCase()}
                                {count > 0 && <span className="opacity-70 font-normal border-l pl-1.5 ml-0.5 border-current/30">{count}</span>}
                              </Badge>
                            </motion.div>
                          )
                        })}
                      </div>
                      {activeFilters.length > 0 && (
                        <Button 
                          size="sm" 
                          variant="ghost" 
                          className="w-full text-xs mt-4 h-8 text-muted-foreground hover:text-destructive transition-colors"
                          onClick={() => setActiveFilters([])}
                        >
                          <X className="w-3 h-3 mr-1" />
                          Reset Filters
                        </Button>
                      )}
                    </CardContent>
                  </Card>

                  <Card className="border-border/30 bg-gradient-to-br from-background to-muted/20 shadow-lg backdrop-blur-sm flex-1">
                    <CardHeader className="pb-3 border-b border-border/30">
                      <CardTitle className="text-sm font-semibold flex items-center gap-2">
                        <Sparkles className="w-4 h-4 text-primary" />
                        Graph Metrics
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-5 pt-4">
                      <div className="grid grid-cols-2 gap-3">
                        <div className="bg-gradient-to-br from-primary/10 to-primary/5 p-3 rounded-xl border border-primary/10 text-center shadow-inner">
                          <div className="text-2xl font-bold font-mono text-primary">{stats?.total_nodes?.toLocaleString() || 0}</div>
                          <div className="text-[10px] text-muted-foreground uppercase tracking-wider mt-0.5 font-semibold">Nodes</div>
                        </div>
                        <div className="bg-gradient-to-br from-blue-500/10 to-blue-500/5 p-3 rounded-xl border border-blue-500/10 text-center shadow-inner">
                          <div className="text-2xl font-bold font-mono text-blue-500">{stats?.total_relationships?.toLocaleString() || 0}</div>
                          <div className="text-[10px] text-muted-foreground uppercase tracking-wider mt-0.5 font-semibold">Edges</div>
                        </div>
                      </div>
                      
                      {stats?.node_counts && Object.keys(stats.node_counts).length > 0 && (
                        <div className="space-y-3">
                          <div className="flex items-center justify-between">
                            <div className="text-[10px] font-semibold uppercase text-muted-foreground tracking-wider">Top Entities</div>
                            <Info className="w-3 h-3 text-muted-foreground/50" />
                          </div>
                          <div className="space-y-2">
                            {Object.entries(stats.node_counts)
                              .sort(([,a], [,b]) => (b as number) - (a as number))
                              .slice(0, 5)
                              .map(([key, value]) => {
                                const colors = ENTITY_COLORS[key] || ENTITY_COLORS.OTHER
                                const maxCount = Math.max(...Object.values(stats.node_counts!).map(v => v as number))
                                const percentage = ((value as number) / maxCount) * 100
                                
                                return (
                                  <motion.div 
                                    key={key} 
                                    className="space-y-1"
                                    initial={{ opacity: 0, x: -10 }}
                                    animate={{ opacity: 1, x: 0 }}
                                    transition={{ duration: 0.3 }}
                                  >
                                    <div className="flex justify-between text-xs items-center">
                                      <span className="flex items-center gap-2 font-medium">
                                        <span 
                                          className="w-2 h-2 rounded-full ring-2 ring-offset-1 ring-offset-background" 
                                          style={{ backgroundColor: colors.bg, '--tw-ring-color': colors.bg } as any} 
                                        />
                                        {key}
                                      </span>
                                      <span className="font-mono text-muted-foreground text-[10px]">{(value as number).toLocaleString()}</span>
                                    </div>
                                    <div className="h-1.5 bg-muted/50 rounded-full overflow-hidden">
                                      <motion.div 
                                        className="h-full rounded-full" 
                                        style={{ backgroundColor: colors.bg }}
                                        initial={{ width: 0 }}
                                        animate={{ width: `${percentage}%` }}
                                        transition={{ duration: 1, ease: "easeOut" }}
                                      />
                                    </div>
                                  </motion.div>
                                )
                              })}
                          </div>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </motion.div>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}
