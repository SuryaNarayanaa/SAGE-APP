import { useState, useEffect, useRef, useMemo } from "react"
import ForceGraph3D from "react-force-graph-3d"
import { 
  RefreshCw,
  X,
  Layers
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

// Entity type colors matching 2D version
const ENTITY_COLORS: Record<string, string> = {
  PERSON: "#F87171",
  ORGANIZATION: "#60A5FA",
  LOCATION: "#34D399",
  DATE: "#FBBF24",
  EVENT: "#A78BFA",
  CONCEPT: "#F472B6",
  PRODUCT: "#FB923C",
  TECHNOLOGY: "#2DD4BF",
  DOCUMENT: "#94A3B8",
  CHUNK: "#64748B",
  OTHER: "#9CA3AF",
}

interface ForceGraphNode extends GraphNode {
  x?: number;
  y?: number;
  z?: number;
  val?: number;
}

interface ForceGraphLink {
  source: string | ForceGraphNode;
  target: string | ForceGraphNode;
  label: string;
}

// Simple 3D implementation with fallback support
export function Insights3D() {
  const graphRef = useRef<any>(null)
  const [searchQuery, setSearchQuery] = useState("")
  const [selectedNode, setSelectedNode] = useState<ForceGraphNode | null>(null)

  const { graphData, refresh: refreshGraph } = useFullGraph(100) 
  const { searchGraph, graphData: searchResults } = useGraphSearch()

  const forceGraphData = useMemo(() => {
    const sourceData = searchResults || graphData
    if (!sourceData) return { nodes: [], links: [] }

    return {
      nodes: sourceData.nodes.map(n => ({ ...n, val: 5 })),
      links: sourceData.links.map(l => ({ ...l }))
    }
  }, [graphData, searchResults])

  const handleSearch = async () => {
    if (searchQuery.trim()) {
      await searchGraph(searchQuery, undefined, 30)
    }
  }

  return (
    <div className="h-full flex flex-col gap-4">
      <div className="flex items-center justify-between p-2">
        <div className="flex items-center gap-4">
          <h2 className="text-xl font-bold flex items-center gap-2">
            <Layers className="w-5 h-5 text-primary" />
            3D Space
          </h2>
          <Input
            placeholder="Search 3D..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
            className="h-8 w-40 text-xs"
          />
        </div>
        <Button variant="outline" size="sm" onClick={() => refreshGraph()}>
          <RefreshCw className="w-4 h-4 mr-2" />
          Reset
        </Button>
      </div>

      <div className="flex-1 border rounded-xl overflow-hidden bg-[#020617] relative">
        <ForceGraph3D
          ref={graphRef}
          graphData={forceGraphData}
          nodeColor={node => ENTITY_COLORS[(node as any).type] || ENTITY_COLORS.OTHER}
          nodeLabel="label"
          nodeOpacity={1}
          nodeRelSize={7}
          linkOpacity={0.3}
          linkColor={() => "#ffffff"}
          onNodeClick={(node: any) => setSelectedNode(node)}
          backgroundColor="#020617"
          showNavInfo={false}
          enableNodeDrag={false} // Performance boost
        />

        {selectedNode && (
          <Card className="absolute top-4 left-4 w-64 bg-slate-900/80 backdrop-blur border-white/10 text-white">
            <CardHeader className="p-4 flex flex-row items-center justify-between">
              <CardTitle className="text-sm truncate">{selectedNode.label}</CardTitle>
              <Button size="icon" variant="ghost" className="h-6 w-6 hover:bg-white/10" onClick={() => setSelectedNode(null)}>
                <X className="w-3 h-3" />
              </Button>
            </CardHeader>
            <CardContent className="p-4 pt-0 space-y-2">
              <Badge variant="outline" className="border-white/20 text-white/70">{selectedNode.type}</Badge>
              <p className="text-[10px] text-white/50 line-clamp-4 leading-relaxed">
                {selectedNode.metadata?.content || selectedNode.metadata?.description || "No context available."}
              </p>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  )
}
