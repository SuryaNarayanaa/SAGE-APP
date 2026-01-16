import * as React from "react"
import { MainLayout } from "@/components/Layout/MainLayout"
import { Dashboard } from "@/components/Dashboard"
import { KnowledgeBase } from "@/components/KnowledgeBase"
import { AskSage } from "@/components/AskSage"
import { Insights } from "@/components/Insights"
import { DocumentDetail } from "@/components/KnowledgeBase/DocumentDetail"
import { GlobalSearch } from "@/components/Search"
import { Settings } from "@/components/Settings"
import { AuthPage } from "@/components/Auth"
import { useAuth } from "@/providers/AuthProvider"
import { useUserDocuments, useWorkspaceStats } from "@/hooks/useAPI"

/**
 * ROOT APP COMPONENT - Integrated with AI Service API
 */
export function App() {
  const [activeTab, setActiveTab] = React.useState("dashboard")
  const [selectedDocId, setSelectedDocId] = React.useState<string | null>(null)
  const [isInitializing, setIsInitializing] = React.useState(true)
  const [backendStatus, setBackendStatus] = React.useState<"checking" | "online" | "offline">("checking")

  const { userId, isAuthenticated, isLoading: authLoading, login, logout } = useAuth()
  
  // Fetch user documents if authenticated
  const { documents, refresh: refreshDocs } = useUserDocuments(userId ?? undefined)
  
  // Fetch real workspace stats from the API
  const { stats: workspaceStats, refresh: refreshStats } = useWorkspaceStats()

  // Check backend health on startup instead of artificial delay
  React.useEffect(() => {
    const checkBackend = async () => {
      try {
        const response = await fetch("http://localhost:8000/health", {
          method: "GET",
          signal: AbortSignal.timeout(5000) // 5 second timeout
        })
        setBackendStatus(response.ok ? "online" : "offline")
      } catch {
        setBackendStatus("offline")
      } finally {
        setIsInitializing(false)
      }
    }
    checkBackend()
  }, [])

  const handleNavigate = (tab: string) => {
    setSelectedDocId(null)
    setActiveTab(tab)
  }

  const handleSelectDoc = (id: string) => {
    setSelectedDocId(id)
    setActiveTab("documents")
  }

  const handleLogin = async (email: string, name: string) => {
    await login(email, name)
  }

  const handleLogout = () => {
    logout()
    setActiveTab("dashboard")
    setSelectedDocId(null)
  }

  // Compute stats data for dashboard using real API data
  const statsData = React.useMemo(() => {
    if (!documents) return undefined
    
    return {
      documentCount: workspaceStats?.documents?.total ?? documents.length,
      queryCount: workspaceStats?.queries?.total ?? 0,
      entityCount: workspaceStats?.entities?.total ?? 0,
      chunkCount: workspaceStats?.chunks?.total ?? 0,
      processingDocuments: documents.filter((d: any) => d.status === "processing").length,
      completedDocuments: documents.filter((d: any) => d.status === "completed").length,
    }
  }, [documents, workspaceStats])

  const renderContent = () => {
    if (activeTab === "documents" && selectedDocId) {
      return <DocumentDetail documentId={selectedDocId} onBack={() => setSelectedDocId(null)} />
    }

    switch (activeTab) {
      case "dashboard": 
        return (
          <Dashboard 
            onNavigate={handleNavigate} 
            onSelectDoc={handleSelectDoc}
            statsData={statsData}
            recentDocsData={documents?.slice(0, 5)}
            isLoading={documents === undefined}
          />
        )
      case "documents": 
        return (
          <KnowledgeBase 
            onSelectDoc={handleSelectDoc}
            documentsData={documents}
            isLoading={documents === undefined}
            onRefresh={() => { refreshDocs(); refreshStats(); }}
          />
        )
      case "query": return <AskSage />
      case "graph": return <Insights />
      case "search": return <GlobalSearch />
      case "settings": return <Settings onLogout={handleLogout} />
      default: return <Dashboard onNavigate={handleNavigate} onSelectDoc={handleSelectDoc} />
    }
  }

  if (isInitializing || authLoading) {
    return (
      <div className="h-screen w-screen flex items-center justify-center bg-background">
        <div className="flex flex-col items-center gap-4">
          <div className="w-12 h-12 rounded-xl bg-primary/10 border border-primary/20 animate-pulse flex items-center justify-center">
             <div className="w-6 h-6 rounded-full bg-primary/40" />
          </div>
          <p className="text-xs font-mono text-muted-foreground animate-pulse tracking-widest uppercase">
            {backendStatus === "checking" ? "Connecting to Neural Cortex..." : "Initializing..."}
          </p>
        </div>
      </div>
    )
  }

  // Show offline warning if backend is down but allow app to continue
  if (backendStatus === "offline" && !isAuthenticated) {
    return (
      <div className="h-screen w-screen flex items-center justify-center bg-background">
        <div className="flex flex-col items-center gap-4 max-w-md text-center px-4">
          <div className="w-12 h-12 rounded-xl bg-destructive/10 border border-destructive/20 flex items-center justify-center">
             <div className="w-6 h-6 rounded-full bg-destructive/40" />
          </div>
          <p className="text-sm font-medium text-foreground">AI Service Offline</p>
          <p className="text-xs text-muted-foreground">
            Cannot connect to the AI service at localhost:8000. Please ensure the backend is running.
          </p>
          <code className="text-[10px] bg-muted/50 px-3 py-2 rounded-lg font-mono text-muted-foreground">
            cd ai_service && uvicorn src.api.main:app --reload
          </code>
          <button 
            onClick={() => window.location.reload()}
            className="text-xs text-primary hover:underline mt-2"
          >
            Retry Connection
          </button>
        </div>
      </div>
    )
  }

  if (!isAuthenticated) {
    return (
      <AuthPage 
        mode="login"
        onSwitch={() => {}} 
        onSuccess={handleLogin}
      />
    )
  }

  return (
    <MainLayout 
      activeTab={activeTab} 
      onTabChange={handleNavigate}
    >
      {renderContent()}
    </MainLayout>
  )
}

export default App;
