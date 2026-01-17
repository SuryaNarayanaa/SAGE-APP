import { useState, useEffect, useRef, useMemo, useCallback } from "react"
import ForceGraph3D from "react-force-graph-3d"
import * as THREE from "three"
import { 
  RefreshCw,
  X,
  Layers,
  Search,
  Maximize2,
  ZoomIn,
  ZoomOut,
  RotateCw,
  Target
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { 
  useFullGraph, 
  useGraphSearch,
  type GraphNode
} from "@/hooks/useAPI"

// Cyber-vibrant colors for entities
const ENTITY_COLORS: Record<string, string> = {
  PERSON: "#ff5e57",      // Neon Red
  ORGANIZATION: "#00d8ff", // Cyber Blue
  LOCATION: "#05c46b",    // Emerald
  DATE: "#ffc048",        // Gold
  EVENT: "#ef57ff",       // Purple
  CONCEPT: "#ff3f34",     // Deep Pink
  PRODUCT: "#ffa801",     // Orange
  TECHNOLOGY: "#00d8ff",  // Teal
  DOCUMENT: "#808e9b",    // Metallic Slate
  CHUNK: "#485460",       // Deep Slate
  OTHER: "#d2dae2",       // Silver
}

interface ForceGraphNode extends GraphNode {
  x?: number;
  y?: number;
  z?: number;
  val?: number;
}

export function Insights3D() {
  const graphRef = useRef<any>(null)
  const [searchQuery, setSearchQuery] = useState("")
  const [selectedNode, setSelectedNode] = useState<ForceGraphNode | null>(null)
  const [isRotating, setIsRotating] = useState(false)
  const [showLabels, setShowLabels] = useState(true)
  const [isDarkMode, setIsDarkMode] = useState(true)

  // Sync with global theme by watching document classes
  useEffect(() => {
    const checkTheme = () => {
      setIsDarkMode(document.documentElement.classList.contains('dark'));
    };
    checkTheme();
    const observer = new MutationObserver(checkTheme);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => observer.disconnect();
  }, []);

  // Theme-aware colors
  const themeColors = useMemo(() => ({
    bg: isDarkMode ? "#020617" : "#f8fafc",
    panelBg: isDarkMode ? "bg-slate-900/95" : "bg-white/95",
    text: isDarkMode ? "text-white" : "text-slate-900",
    textMuted: isDarkMode ? "text-white/60" : "text-slate-500",
    border: isDarkMode ? "border-white/20" : "border-slate-200",
    link: isDarkMode ? "#475569" : "#cbd5e1",
    starColor: isDarkMode ? 0x888888 : 0xcccccc
  }), [isDarkMode]);

  const { graphData, refresh: refreshGraph } = useFullGraph(150) 
  const { searchGraph, graphData: searchResults } = useGraphSearch()

  // Create Adaptive Background
  const starField = useMemo(() => {
    const geometry = new THREE.BufferGeometry();
    const vertices = [];
    for (let i = 0; i < 2000; i++) {
      vertices.push(
        THREE.MathUtils.randFloatSpread(2000),
        THREE.MathUtils.randFloatSpread(2000),
        THREE.MathUtils.randFloatSpread(2000)
      );
    }
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
    const material = new THREE.PointsMaterial({ 
      color: themeColors.starColor, 
      size: 0.7,
      transparent: true,
      opacity: isDarkMode ? 0.6 : 0.3
    });
    return new THREE.Points(geometry, material);
  }, [themeColors, isDarkMode]);

  const forceGraphData = useMemo(() => {
    const sourceData = searchResults || graphData
    if (!sourceData) return { nodes: [], links: [] }

    return {
      nodes: sourceData.nodes.map(n => ({ 
        ...n, 
        val: Math.max(4, Math.min(12, (n as any).size || 6)) 
      })),
      links: sourceData.links.map(l => ({ ...l }))
    }
  }, [graphData, searchResults])

  useEffect(() => {
    if (graphRef.current) {
      graphRef.current.scene().add(starField);
      const ambientLight = new THREE.AmbientLight(0xffffff, isDarkMode ? 0.4 : 0.8);
      const directionalLight = new THREE.DirectionalLight(0xffffff, isDarkMode ? 0.8 : 0.4);
      directionalLight.position.set(100, 100, 100);
      graphRef.current.scene().add(ambientLight);
      graphRef.current.scene().add(directionalLight);
    }
  }, [starField, isDarkMode]);

  const handleSearch = async () => {
    if (searchQuery.trim()) {
      const results = await searchGraph(searchQuery, undefined, 50)
      if (results && results.nodes.length > 0) {
        focusNode(results.nodes[0]);
      }
    }
  }

  const handleFitView = useCallback(() => {
    graphRef.current?.zoomToFit(800, 100);
  }, []);

  const handleZoom = (factor: number) => {
    if (graphRef.current) {
      const pos = graphRef.current.cameraPosition();
      graphRef.current.cameraPosition({
        x: pos.x * factor,
        y: pos.y * factor,
        z: pos.z * factor
      }, undefined, 600);
    }
  };

  const handleViewAngle = (type: 'top' | 'front' | 'side') => {
    if (graphRef.current) {
      const dist = 400;
      switch(type) {
        case 'top': graphRef.current.cameraPosition({ x: 0, y: dist, z: 0 }, { x: 0, y: 0, z: 0 }, 1000); break;
        case 'front': graphRef.current.cameraPosition({ x: 0, y: 0, z: dist }, { x: 0, y: 0, z: 0 }, 1000); break;
        case 'side': graphRef.current.cameraPosition({ x: dist, y: 0, z: 0 }, { x: 0, y: 0, z: 0 }, 1000); break;
      }
    }
  };

  const focusNode = (node: any) => {
    setSelectedNode(node);
    if (graphRef.current) {
      const distance = 80;
      const distRatio = 1 + distance/Math.hypot(node.x, node.y, node.z);
      graphRef.current.cameraPosition(
        { x: node.x * distRatio, y: node.y * distRatio, z: node.z * distRatio },
        node,
        2000
      );
    }
  };

  useEffect(() => {
    if (isRotating && graphRef.current) {
      const interval = setInterval(() => {
        const { x, y, z } = graphRef.current.cameraPosition();
        const dist = Math.hypot(x, z);
        const currentAngle = Math.atan2(x, z);
        const newAngle = currentAngle + 0.005;
        graphRef.current.cameraPosition({
          x: dist * Math.sin(newAngle),
          z: dist * Math.cos(newAngle)
        });
      }, 20);
      return () => clearInterval(interval);
    }
  }, [isRotating]);

  return (
    <div className="h-full flex flex-col gap-0 relative transition-colors duration-300" style={{ backgroundColor: themeColors.bg }}>
      <div className="absolute top-6 left-6 z-20 flex flex-col gap-4 pointer-events-none">
        <div className={`pointer-events-auto ${themeColors.panelBg} backdrop-blur-xl border ${themeColors.border} p-4 rounded-2xl shadow-xl flex flex-col gap-3 w-64 ${themeColors.text}`}>
          <div className="flex items-center gap-2 mb-1">
            <Layers className={`w-4 h-4 ${isDarkMode ? 'text-cyan-400' : 'text-cyan-600'}`} />
            <h2 className="text-sm font-bold tracking-tight uppercase text-inherit">Neural Space</h2>
          </div>
          <div className="relative">
            <Search className={`absolute left-2.5 top-2.5 h-3.5 w-3.5 ${isDarkMode ? 'text-white/60' : 'text-slate-400'}`} />
            <Input
              placeholder="Query entities..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSearch()}
              className={`h-9 w-full pl-9 text-xs ${isDarkMode ? 'bg-white/10 border-white/10' : 'bg-slate-100 border-slate-200'} ${themeColors.text} rounded-lg focus:ring-cyan-500/50 transition-all placeholder:text-slate-400`}
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <Button variant="outline" size="sm" className={`h-8 text-[10px] uppercase font-bold ${isDarkMode ? 'border-white/20 bg-white/5 hover:bg-white/15' : 'border-slate-200 bg-slate-50 hover:bg-slate-100'} ${themeColors.text}`} onClick={handleFitView}>
              <Maximize2 className={`w-3 h-3 mr-2 ${isDarkMode ? 'text-cyan-400' : 'text-cyan-600'}`} /> Center
            </Button>
            <Button variant="outline" size="sm" className={`h-8 text-[10px] uppercase font-bold ${isDarkMode ? 'border-white/20 bg-white/5 hover:bg-white/15' : 'border-slate-200 bg-slate-50 hover:bg-slate-100'} ${themeColors.text}`} onClick={() => refreshGraph()}>
              <RefreshCw className={`w-3 h-3 mr-2 ${isDarkMode ? 'text-cyan-400' : 'text-cyan-600'}`} /> Reset
            </Button>
          </div>
          <div className="flex flex-col gap-2 pt-1">
            <div className="flex items-center justify-between mb-1">
              <span className={`text-[10px] ${themeColors.textMuted} uppercase font-bold tracking-widest text-left`}>Spatial Labels</span>
              <Switch checked={showLabels} onCheckedChange={setShowLabels} className="scale-75 origin-right" />
            </div>
            <span className={`text-[10px] ${themeColors.textMuted} uppercase font-bold tracking-widest text-left`}>Camera Presets</span>
            <div className="flex gap-1">
              <Button variant="ghost" size="sm" className={`h-7 flex-1 text-[9px] border ${isDarkMode ? 'border-white/10' : 'border-slate-100'} hover:bg-slate-500/10 ${themeColors.text}`} onClick={() => handleViewAngle('top')}>TOP</Button>
              <Button variant="ghost" size="sm" className={`h-7 flex-1 text-[9px] border ${isDarkMode ? 'border-white/10' : 'border-slate-100'} hover:bg-slate-500/10 ${themeColors.text}`} onClick={() => handleViewAngle('front')}>FRONT</Button>
              <Button variant="ghost" size="sm" className={`h-7 flex-1 text-[9px] border ${isDarkMode ? 'border-white/10' : 'border-slate-100'} hover:bg-slate-500/10 ${themeColors.text}`} onClick={() => handleViewAngle('side')}>SIDE</Button>
            </div>
          </div>
        </div>
        {selectedNode && (
          <Card className={`pointer-events-auto w-64 ${themeColors.panelBg} backdrop-blur-2xl border ${themeColors.border} shadow-2xl ${themeColors.text} animate-in slide-in-from-left-4`}>
            <CardHeader className={`p-4 flex flex-row items-center justify-between space-y-0 border-b ${isDarkMode ? 'border-white/5' : 'border-slate-100'}`}>
              <CardTitle className="text-sm font-bold truncate max-w-[150px]">{selectedNode.label}</CardTitle>
              <div className="flex gap-1">
                <Button size="icon" variant="ghost" className={`h-6 w-6 hover:bg-slate-500/10 rounded-full ${themeColors.textMuted} hover:${themeColors.text}`} onClick={() => focusNode(selectedNode)}>
                  <Target className={`w-3 h-3 ${isDarkMode ? 'text-cyan-400' : 'text-cyan-600'}`} />
                </Button>
                <Button size="icon" variant="ghost" className={`h-6 w-6 hover:bg-slate-500/10 rounded-full ${themeColors.textMuted} hover:${themeColors.text}`} onClick={() => setSelectedNode(null)}>
                  <X className="w-3 h-3" />
                </Button>
              </div>
            </CardHeader>
            <CardContent className="p-4 pt-4 space-y-3">
              <Badge className={`${isDarkMode ? 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40' : 'bg-cyan-50/80 text-cyan-700 border-cyan-200'} text-[10px] font-bold px-2 py-0`}>
                {selectedNode.type}
              </Badge>
              <p className={`text-[11px] ${isDarkMode ? 'text-white/80' : 'text-slate-600'} leading-relaxed font-medium line-clamp-6`}>
                {selectedNode.metadata?.content || selectedNode.metadata?.description || "No neural context available for this entity."}
              </p>
            </CardContent>
          </Card>
        )}
      </div>
      <div className="absolute right-6 top-1/2 -translate-y-1/2 z-20 flex flex-col gap-2">
        <div className={`${themeColors.panelBg} backdrop-blur-xl border ${themeColors.border} p-2 rounded-xl shadow-2xl flex flex-col gap-2`}>
          <Button variant="ghost" size="icon" className={`h-9 w-9 rounded-lg transition-all ${isRotating ? (isDarkMode ? 'bg-cyan-500/20 text-cyan-400' : 'bg-cyan-50 text-cyan-600') : `${themeColors.textMuted} hover:bg-slate-500/10 hover:${themeColors.text}`}`} onClick={() => setIsRotating(!isRotating)} title="Auto-Orbit">
            <RotateCw className={`w-4 h-4 ${isRotating ? 'animate-spin-slow' : ''}`} />
          </Button>
          <div className={`h-px ${isDarkMode ? 'bg-white/10' : 'bg-slate-100'} mx-1`} />
          <Button variant="ghost" size="icon" className={`h-9 w-9 rounded-lg ${themeColors.textMuted} hover:bg-slate-500/10 hover:${themeColors.text}`} onClick={() => handleZoom(0.8)} title="Zoom In">
            <ZoomIn className="w-4 h-4" />
          </Button>
          <Button variant="ghost" size="icon" className={`h-9 w-9 rounded-lg ${themeColors.textMuted} hover:bg-slate-500/10 hover:${themeColors.text}`} onClick={() => handleZoom(1.2)} title="Zoom Out">
            <ZoomOut className="w-4 h-4" />
          </Button>
          <div className={`h-px ${isDarkMode ? 'bg-white/10' : 'bg-slate-100'} mx-1`} />
          <Button variant="ghost" size="icon" className={`h-9 w-9 rounded-lg ${themeColors.textMuted} hover:bg-slate-500/10 hover:${themeColors.text}`} onClick={handleFitView} title="Fit Space">
            <Target className="w-4 h-4" />
          </Button>
        </div>
      </div>
      <div className="flex-1 relative">
        <ForceGraph3D
          ref={graphRef}
          graphData={forceGraphData}
          nodeThreeObject={(node: any) => {
            const color = ENTITY_COLORS[node.type] || ENTITY_COLORS.OTHER;
            const size = node.val || 6;
            const group = new THREE.Group();
            const geometry = new THREE.SphereGeometry(size, 24, 24);
            const material = new THREE.MeshPhongMaterial({ 
              color: color,
              emissive: color,
              emissiveIntensity: isDarkMode ? 0.6 : 0.3,
              shininess: 90,
              transparent: true,
              opacity: isDarkMode ? 0.85 : 0.95
            });
            const sphere = new THREE.Mesh(geometry, material);
            group.add(sphere);
            if (showLabels) {
              const canvas = document.createElement('canvas');
              const context = canvas.getContext('2d')!;
              canvas.width = 256; canvas.height = 64;
              context.font = 'Bold 28px Inter, Arial, sans-serif';
              context.textAlign = 'center';
              context.textBaseline = 'middle';
              context.shadowColor = isDarkMode ? 'black' : 'rgba(255,255,255,0.8)';
              context.shadowBlur = isDarkMode ? 12 : 4;
              context.fillStyle = isDarkMode ? 'white' : '#1e293b';
              context.fillText(node.label, 128, 32);
              const texture = new THREE.CanvasTexture(canvas);
              const spriteMaterial = new THREE.SpriteMaterial({ map: texture, transparent: true });
              const sprite = new THREE.Sprite(spriteMaterial);
              sprite.scale.set(size * 4, size, 1);
              sprite.position.y = size + 4;
              group.add(sprite);
            }
            return group;
          }}
          nodeThreeObjectExtend={false}
          nodeLabel={node => `
            <div style="background: ${isDarkMode ? 'rgba(15, 23, 42, 0.95)' : 'rgba(255, 255, 255, 0.95)'}; backdrop-filter: blur(12px); border: 1px solid ${isDarkMode ? 'rgba(255,255,255,0.2)' : 'rgba(0,0,0,0.1)'}; border-radius: 12px; padding: 12px; box-shadow: 0 10px 40px rgba(0,0,0,${isDarkMode ? '0.8' : '0.2'}); font-family: 'Inter', sans-serif;">
              <div style="color: ${(ENTITY_COLORS[(node as any).type] || ENTITY_COLORS.OTHER)}; font-weight: 800; font-size: 14px; margin-bottom: 4px;">${(node as any).label}</div>
              <div style="color: ${isDarkMode ? 'rgba(255,255,255,0.7)' : 'rgba(0,0,0,0.5)'}; font-size: 10px; text-transform: uppercase; letter-spacing: 1px; font-weight: 600;">${(node as any).type}</div>
            </div>
          `}
          linkWidth={1.5}
          linkOpacity={isDarkMode ? 0.15 : 0.25}
          linkColor={() => themeColors.link}
          linkDirectionalParticles={4}
          linkDirectionalParticleSpeed={0.004}
          linkDirectionalParticleWidth={2.5}
          linkDirectionalParticleColor={link => {
             const target: any = link.target;
             return ENTITY_COLORS[target.type] || "#60A5FA";
          }}
          d3VelocityDecay={0.2}
          onNodeClick={focusNode}
          backgroundColor={themeColors.bg}
          showNavInfo={false}
        />
        <div className={`absolute bottom-8 left-8 ${themeColors.panelBg} backdrop-blur-xl p-4 rounded-2xl border ${themeColors.border} grid grid-cols-2 gap-x-6 gap-y-2 z-20 shadow-2xl`}>
          {Object.entries(ENTITY_COLORS).slice(0, 8).map(([type, color]) => (
            <div key={type} className="flex items-center gap-2 text-inherit">
              <div className="w-1.5 h-1.5 rounded-full shadow-[0_0_10px_rgba(255,255,255,0.3)]" style={{ backgroundColor: color }} />
              <span className={`text-[10px] ${themeColors.textMuted} font-bold uppercase tracking-wider`}>{type}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
