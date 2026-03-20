/**
 * Knowledge Graph Visualization Component
 * 
 * Interactive force-directed graph visualization using react-force-graph-2d.
 * Displays documents, chunks, and entities with their relationships.
 */

import { useState, useCallback, useRef, useEffect } from "react"
import ForceGraph2D from "react-force-graph-2d"
import {
  ZoomIn,
  ZoomOut,
  Maximize2,
  RotateCcw,
  Search,
  Loader2,
  AlertCircle,
  FileText,
  Box,
  Users,
  MapPin,
  Calendar,
  Building,
  Tag,
  Cpu,
  Package,
  HelpCircle,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { getAIServiceUrl } from "@/lib/config"

const API_BASE_URL = getAIServiceUrl()
import { cn } from "@/lib/utils"

// ============================================================================
// TYPES
// ============================================================================

interface GraphNode {
  id: string
  label: string
  type: string
  size: number
  color?: string
  metadata?: Record<string, any>
  x?: number
  y?: number
  fx?: number
  fy?: number
}

interface GraphLink {
  source: string | GraphNode
  target: string | GraphNode
  label: string
  weight?: number
}

interface GraphData {
  nodes: GraphNode[]
  links: GraphLink[]
  stats?: Record<string, any>
}

interface GraphVisualizationProps {
  documentId?: string
  className?: string
  height?: number
  showControls?: boolean
  showLegend?: boolean
  showStats?: boolean
  onNodeClick?: (node: GraphNode) => void
}

// ============================================================================
// CONSTANTS
// ============================================================================

const ENTITY_COLORS: Record<string, string> = {
  document: "#3B82F6",   // Blue
  chunk: "#D7BDE2",      // Light purple
  PERSON: "#FF6B6B",     // Red
  ORGANIZATION: "#4ECDC4", // Teal
  LOCATION: "#45B7D1",   // Light blue
  DATE: "#96CEB4",       // Green
  EVENT: "#FFEAA7",      // Yellow
  CONCEPT: "#DDA0DD",    // Plum
  PRODUCT: "#98D8C8",    // Mint
  TECHNOLOGY: "#F7DC6F", // Gold
  OTHER: "#AEB6BF",      // Gray
}

const ENTITY_ICONS: Record<string, any> = {
  document: FileText,
  chunk: Box,
  PERSON: Users,
  ORGANIZATION: Building,
  LOCATION: MapPin,
  DATE: Calendar,
  CONCEPT: Tag,
  TECHNOLOGY: Cpu,
  PRODUCT: Package,
  OTHER: HelpCircle,
}

// ============================================================================
// COMPONENT
// ============================================================================

export function GraphVisualization({
  documentId,
  className,
  height = 600,
  showControls = true,
  showLegend = true,
  showStats = true,
  onNodeClick,
}: GraphVisualizationProps) {
  const graphRef = useRef<any>(null)
  const containerRef = useRef<HTMLDivElement>(null)

  // State
  const [graphData, setGraphData] = useState<GraphData | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null)
  const [searchQuery, setSearchQuery] = useState("")
  const [showChunks, setShowChunks] = useState(true)
  const [showEntities, setShowEntities] = useState(true)
  const [maxNodes, setMaxNodes] = useState(100)
  const [highlightNodes, setHighlightNodes] = useState<Set<string>>(new Set())
  const [highlightLinks, setHighlightLinks] = useState<Set<string>>(new Set())
  const [hoverNode, setHoverNode] = useState<GraphNode | null>(null)

  // ============================================================================
  // DATA FETCHING
  // ============================================================================

  const fetchGraphData = useCallback(async () => {
    setIsLoading(true)
    setError(null)

    try {
      let url: string
      if (documentId) {
        url = `${API_BASE_URL}/graph/document/${documentId}?includeChunks=${showChunks}&includeEntities=${showEntities}&maxNodes=${maxNodes}`
      } else {
        url = `${API_BASE_URL}/graph/full?includeChunks=${showChunks}&maxNodes=${maxNodes}`
      }

      const response = await fetch(url)
      if (!response.ok) {
        throw new Error(`Failed to fetch graph data: ${response.statusText}`)
      }

      const data: GraphData = await response.json()
      setGraphData(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load graph")
    } finally {
      setIsLoading(false)
    }
  }, [documentId, showChunks, showEntities, maxNodes])

  useEffect(() => {
    fetchGraphData()
  }, [fetchGraphData])

  // ============================================================================
  // HANDLERS
  // ============================================================================

  const handleNodeClick = useCallback((node: GraphNode) => {
    setSelectedNode(node)
    onNodeClick?.(node)

    // Center on node
    if (graphRef.current) {
      graphRef.current.centerAt(node.x, node.y, 500)
      graphRef.current.zoom(2, 500)
    }
  }, [onNodeClick])

  const handleNodeHover = useCallback((node: GraphNode | null) => {
    setHoverNode(node)

    if (!node) {
      setHighlightNodes(new Set())
      setHighlightLinks(new Set())
      return
    }

    // Highlight connected nodes and links
    const connectedNodes = new Set<string>([node.id])
    const connectedLinks = new Set<string>()

    graphData?.links.forEach((link) => {
      const sourceId = typeof link.source === "string" ? link.source : link.source.id
      const targetId = typeof link.target === "string" ? link.target : link.target.id

      if (sourceId === node.id || targetId === node.id) {
        connectedNodes.add(sourceId)
        connectedNodes.add(targetId)
        connectedLinks.add(`${sourceId}-${targetId}`)
      }
    })

    setHighlightNodes(connectedNodes)
    setHighlightLinks(connectedLinks)
  }, [graphData])

  const handleZoomIn = useCallback(() => {
    if (graphRef.current) {
      const currentZoom = graphRef.current.zoom()
      graphRef.current.zoom(currentZoom * 1.5, 300)
    }
  }, [])

  const handleZoomOut = useCallback(() => {
    if (graphRef.current) {
      const currentZoom = graphRef.current.zoom()
      graphRef.current.zoom(currentZoom / 1.5, 300)
    }
  }, [])

  const handleReset = useCallback(() => {
    if (graphRef.current) {
      graphRef.current.zoomToFit(400)
    }
    setSelectedNode(null)
    setSearchQuery("")
    setHighlightNodes(new Set())
    setHighlightLinks(new Set())
  }, [])

  const handleSearch = useCallback(() => {
    if (!searchQuery || !graphData) return

    const matchingNodes = graphData.nodes.filter((node) =>
      node.label.toLowerCase().includes(searchQuery.toLowerCase())
    )

    if (matchingNodes.length > 0) {
      const firstMatch = matchingNodes[0]
      setHighlightNodes(new Set(matchingNodes.map((n) => n.id)))
      handleNodeClick(firstMatch)
    }
  }, [searchQuery, graphData, handleNodeClick])

  // ============================================================================
  // RENDER HELPERS
  // ============================================================================

  const getNodeColor = useCallback((node: GraphNode): string => {
    if (highlightNodes.size > 0 && !highlightNodes.has(node.id)) {
      return "#E5E7EB" // Gray out non-highlighted
    }
    return node.color || ENTITY_COLORS[node.type] || ENTITY_COLORS.OTHER
  }, [highlightNodes])

  const getLinkColor = useCallback((link: GraphLink): string => {
    const sourceId = typeof link.source === "string" ? link.source : link.source.id
    const targetId = typeof link.target === "string" ? link.target : link.target.id
    const linkKey = `${sourceId}-${targetId}`

    if (highlightLinks.size > 0 && !highlightLinks.has(linkKey)) {
      return "#E5E7EB" // Gray out non-highlighted
    }
    return "#94A3B8"
  }, [highlightLinks])

  const getLinkWidth = useCallback((link: GraphLink): number => {
    const sourceId = typeof link.source === "string" ? link.source : link.source.id
    const targetId = typeof link.target === "string" ? link.target : link.target.id
    const linkKey = `${sourceId}-${targetId}`

    if (highlightLinks.has(linkKey)) {
      return 2
    }
    return link.weight || 1
  }, [highlightLinks])

  const paintNode = useCallback((node: GraphNode, ctx: CanvasRenderingContext2D, globalScale: number) => {
    const label = node.label
    const fontSize = Math.max(12 / globalScale, 4)
    const nodeSize = (node.size || 1) * 5
    const color = getNodeColor(node)

    // Draw node circle
    ctx.beginPath()
    ctx.arc(node.x || 0, node.y || 0, nodeSize, 0, 2 * Math.PI)
    ctx.fillStyle = color
    ctx.fill()

    // Draw border for selected/hovered
    if (selectedNode?.id === node.id || hoverNode?.id === node.id) {
      ctx.strokeStyle = "#1F2937"
      ctx.lineWidth = 2 / globalScale
      ctx.stroke()
    }

    // Draw label
    if (globalScale > 0.5) {
      ctx.font = `${fontSize}px Inter, sans-serif`
      ctx.textAlign = "center"
      ctx.textBaseline = "top"
      ctx.fillStyle = "#1F2937"
      
      // Truncate label if too long
      const displayLabel = label.length > 15 ? label.substring(0, 12) + "..." : label
      ctx.fillText(displayLabel, node.x || 0, (node.y || 0) + nodeSize + 2)
    }
  }, [getNodeColor, selectedNode, hoverNode])

  // ============================================================================
  // RENDER
  // ============================================================================

  if (isLoading) {
    return (
      <div className={cn("flex items-center justify-center", className)} style={{ height }}>
        <div className="flex flex-col items-center gap-2">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
          <p className="text-sm text-muted-foreground">Loading knowledge graph...</p>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className={cn("flex items-center justify-center", className)} style={{ height }}>
        <div className="flex flex-col items-center gap-2">
          <AlertCircle className="h-8 w-8 text-destructive" />
          <p className="text-sm text-destructive">{error}</p>
          <Button variant="outline" size="sm" onClick={fetchGraphData}>
            Retry
          </Button>
        </div>
      </div>
    )
  }

  if (!graphData || graphData.nodes.length === 0) {
    return (
      <div className={cn("flex items-center justify-center", className)} style={{ height }}>
        <div className="flex flex-col items-center gap-2">
          <Box className="h-8 w-8 text-muted-foreground" />
          <p className="text-sm text-muted-foreground">No graph data available</p>
          <p className="text-xs text-muted-foreground">Process some documents to build the knowledge graph</p>
        </div>
      </div>
    )
  }

  return (
    <div className={cn("flex flex-col gap-4", className)}>
      {/* Controls */}
      {showControls && (
        <div className="flex items-center justify-between gap-4 flex-wrap">
          {/* Search */}
          <div className="flex items-center gap-2">
            <Input
              placeholder="Search nodes..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSearch()}
              className="w-48"
            />
            <Button variant="outline" size="icon" onClick={handleSearch}>
              <Search className="h-4 w-4" />
            </Button>
          </div>

          {/* Filters */}
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <Switch
                id="show-chunks"
                checked={showChunks}
                onCheckedChange={setShowChunks}
              />
              <label htmlFor="show-chunks" className="text-sm">Chunks</label>
            </div>
            <div className="flex items-center gap-2">
              <Switch
                id="show-entities"
                checked={showEntities}
                onCheckedChange={setShowEntities}
              />
              <label htmlFor="show-entities" className="text-sm">Entities</label>
            </div>
            <Select value={String(maxNodes)} onValueChange={(v) => setMaxNodes(Number(v))}>
              <SelectTrigger className="w-28">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="50">50 nodes</SelectItem>
                <SelectItem value="100">100 nodes</SelectItem>
                <SelectItem value="200">200 nodes</SelectItem>
                <SelectItem value="500">500 nodes</SelectItem>
              </SelectContent>
            </Select>
          </div>

          {/* Zoom Controls */}
          <div className="flex items-center gap-1">
            <Button variant="outline" size="icon" onClick={handleZoomIn}>
              <ZoomIn className="h-4 w-4" />
            </Button>
            <Button variant="outline" size="icon" onClick={handleZoomOut}>
              <ZoomOut className="h-4 w-4" />
            </Button>
            <Button variant="outline" size="icon" onClick={handleReset}>
              <RotateCcw className="h-4 w-4" />
            </Button>
            <Button
              variant="outline"
              size="icon"
              onClick={() => graphRef.current?.zoomToFit(400)}
            >
              <Maximize2 className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}

      {/* Graph Container */}
      <div className="relative border rounded-lg overflow-hidden bg-background" ref={containerRef}>
        <ForceGraph2D
          ref={graphRef}
          graphData={graphData}
          width={containerRef.current?.clientWidth || 800}
          height={height}
          nodeId="id"
          nodeLabel={(node: any) => `${node.label} (${node.type})`}
          nodeCanvasObject={paintNode}
          nodePointerAreaPaint={(node: any, color, ctx) => {
            ctx.fillStyle = color
            ctx.beginPath()
            ctx.arc(node.x, node.y, (node.size || 1) * 5, 0, 2 * Math.PI)
            ctx.fill()
          }}
          linkColor={getLinkColor}
          linkWidth={getLinkWidth}
          linkLabel={(link: any) => link.label}
          linkDirectionalArrowLength={4}
          linkDirectionalArrowRelPos={1}
          onNodeClick={(node: any) => handleNodeClick(node as GraphNode)}
          onNodeHover={(node: any) => handleNodeHover(node as GraphNode | null)}
          cooldownTicks={100}
          onEngineStop={() => graphRef.current?.zoomToFit(400)}
          enableNodeDrag={true}
          enableZoomInteraction={true}
          enablePanInteraction={true}
        />

        {/* Legend */}
        {showLegend && (
          <div className="absolute bottom-4 left-4 bg-background/90 backdrop-blur-sm border rounded-lg p-3">
            <h4 className="text-xs font-semibold mb-2">Legend</h4>
            <div className="grid grid-cols-2 gap-1 text-xs">
              {Object.entries(ENTITY_COLORS).slice(0, 8).map(([type, color]) => {
                const Icon = ENTITY_ICONS[type] || HelpCircle
                return (
                  <div key={type} className="flex items-center gap-1">
                    <div
                      className="w-3 h-3 rounded-full"
                      style={{ backgroundColor: color }}
                    />
                    <Icon className="w-3 h-3" />
                    <span className="capitalize">{type.toLowerCase()}</span>
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* Stats */}
        {showStats && graphData.stats && (
          <div className="absolute top-4 right-4 bg-background/90 backdrop-blur-sm border rounded-lg p-3">
            <h4 className="text-xs font-semibold mb-2">Graph Stats</h4>
            <div className="space-y-1 text-xs">
              <div className="flex justify-between gap-4">
                <span className="text-muted-foreground">Nodes:</span>
                <span className="font-medium">{graphData.stats.node_count}</span>
              </div>
              <div className="flex justify-between gap-4">
                <span className="text-muted-foreground">Links:</span>
                <span className="font-medium">{graphData.stats.link_count}</span>
              </div>
              {graphData.stats.entity_count !== undefined && (
                <div className="flex justify-between gap-4">
                  <span className="text-muted-foreground">Entities:</span>
                  <span className="font-medium">{graphData.stats.entity_count}</span>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Selected Node Details */}
      {selectedNode && (
        <Card>
          <CardHeader className="py-3">
            <CardTitle className="text-sm flex items-center gap-2">
              <div
                className="w-3 h-3 rounded-full"
                style={{ backgroundColor: getNodeColor(selectedNode) }}
              />
              {selectedNode.label}
              <Badge variant="outline" className="ml-2">{selectedNode.type}</Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="py-3">
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
              {selectedNode.metadata && Object.entries(selectedNode.metadata).map(([key, value]) => (
                value !== null && value !== undefined && (
                  <div key={key}>
                    <dt className="text-muted-foreground capitalize">{key.replace(/_/g, " ")}</dt>
                    <dd className="font-medium truncate">
                      {typeof value === "object" ? JSON.stringify(value) : String(value)}
                    </dd>
                  </div>
                )
              ))}
            </dl>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

export default GraphVisualization
