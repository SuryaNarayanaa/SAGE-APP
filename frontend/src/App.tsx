import * as React from "react"
import { Routes, Route, Navigate, useNavigate, useParams } from "react-router-dom"
import { MainLayout } from "@/components/Layout/MainLayout"
import { Dashboard } from "@/components/Dashboard"
import { KnowledgeBase } from "@/components/KnowledgeBase"
import { AskSage } from "@/components/AskSage"
import { Insights } from "@/components/Insights"
import { DocumentDetail } from "@/components/KnowledgeBase/DocumentDetail"
import { GlobalSearch } from "@/components/Search"
import { Settings } from "@/components/Settings"
import { AuthPage } from "@/components/Auth"
import { AcceptInvitation } from "@/components/Settings/AcceptInvitation"
import { LandingPage } from "@/components/Marketing/LandingPage"
import { HelpCenter } from "@/components/Support/HelpCenter"
import { VideoTutorials } from "@/components/Support/VideoTutorials"
import { CustomerSupport } from "@/components/Support/CustomerSupport"
import { useAuth } from "@/providers/AuthProvider"
import { useUserDocuments, useWorkspaceStats } from "@/hooks/useAPI"

/**
 * ROOT APP COMPONENT - Integrated with AI Service API and React Router
 */
export function App() {
  const [isInitializing, setIsInitializing] = React.useState(true)
  const [backendStatus, setBackendStatus] = React.useState<"checking" | "online" | "offline">("checking")

  const { userId, isAuthenticated, isLoading: authLoading, login, logout } = useAuth()
  const navigate = useNavigate()
  
  // Fetch user documents if authenticated
  const { 
    documents, 
    isLoading: docsLoading, 
    error: docsError, 
    refresh: refreshDocs 
  } = useUserDocuments(userId ?? undefined)
  
  // Fetch real workspace stats from the API
  const { stats: workspaceStats, refresh: refreshStats } = useWorkspaceStats(userId ?? undefined)

  // Check backend health on startup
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

  const handleLogin = async (email: string, name: string) => {
    await login(email, name)
  }

  const handleLogout = () => {
    logout()
    navigate("/")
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
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/accept-invite" element={<AcceptInvitation />} />
        <Route path="/auth" element={
          <AuthPage 
            mode="login"
            onSwitch={() => {}} 
            onSuccess={handleLogin}
          />
        } />
        <Route path="*" element={<Navigate to="/auth" replace />} />
      </Routes>
    )
  }

  return (
    <MainLayout>
      <Routes>
        <Route path="/" element={
          <Dashboard 
            onNavigate={(tab) => navigate(tab === "dashboard" ? "/" : `/${tab}`)} 
            onSelectDoc={(id) => navigate(`/documents/${id}`)}
            statsData={statsData}
            recentDocsData={documents?.slice(0, 5)}
            isLoading={documents === undefined}
          />
        } />
        <Route path="/documents" element={
          <KnowledgeBase 
            onSelectDoc={(id) => navigate(`/documents/${id}`)}
            documentsData={documents}
            isLoading={docsLoading && documents === undefined}
            error={docsError}
            onRefresh={() => { refreshDocs(); refreshStats(); }}
          />
        } />
        <Route path="/documents/:documentId" element={
          <DocumentDetailWrapper />
        } />
        <Route path="/ask" element={<AskSage documents={documents} />} />
        <Route path="/insights" element={<Insights />} />
        <Route path="/search" element={<GlobalSearch />} />
        <Route path="/settings" element={<Settings onLogout={handleLogout} />} />
        <Route path="/help" element={<HelpCenter />} />
        <Route path="/tutorials" element={<VideoTutorials />} />
        <Route path="/support" element={<CustomerSupport />} />
        <Route path="/accept-invite" element={<AcceptInvitation />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </MainLayout>
  )
}

/**
 * Wrapper for DocumentDetail to extract params from URL
 */
function DocumentDetailWrapper() {
  const { documentId } = useParams<{ documentId: string }>()
  const navigate = useNavigate()
  
  if (!documentId) return <Navigate to="/documents" />
  
  return <DocumentDetail documentId={documentId} onBack={() => navigate("/documents")} />
}

export default App;
