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
import { useUserDocuments } from "@/hooks/useConvex"
import { useQuery } from "convex/react"
import { api } from "../../convex/_generated/api"
import type { Doc } from "../../convex/_generated/dataModel"

/**
 * ROOT APP COMPONENT - Integrated with Convex backend
 */
export function App() {
  const [activeTab, setActiveTab] = React.useState("dashboard")
  const [selectedDocId, setSelectedDocId] = React.useState<string | null>(null)
  const [isInitializing, setIsInitializing] = React.useState(true)

  const { user, userId, isAuthenticated, isLoading: authLoading, login, logout } = useAuth()
  
  // Fetch user documents if authenticated
  const documents = useUserDocuments(userId ?? undefined)
  
  // Get workspace stats if user has a workspace
  const workspaceId = user?.workspaceId
  const workspaceStats = useQuery(
    api.users.getWorkspaceStats,
    workspaceId ? { workspaceId } : "skip"
  )

  // Simulate initialization delay
  React.useEffect(() => {
    const timer = setTimeout(() => {
      setIsInitializing(false)
    }, 1200)
    return () => clearTimeout(timer)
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

  // Compute stats data for dashboard
  const statsData = React.useMemo(() => {
    if (!documents) return undefined
    
    return {
      documentCount: documents.length,
      queryCount: workspaceStats?.queryCount ?? 0,
      processingDocuments: documents.filter((d: Doc<"documents">) => d.status === "processing").length,
      completedDocuments: documents.filter((d: Doc<"documents">) => d.status === "completed").length,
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
          <p className="text-xs font-mono text-muted-foreground animate-pulse tracking-widest uppercase">Initializing Neural Cortex...</p>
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
