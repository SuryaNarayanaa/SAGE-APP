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

/**
 * ROOT APP COMPONENT - frontend-only stable version
 */
export function App() {
  const [activeTab, setActiveTab] = React.useState("dashboard")
  const [isAuthenticated, setIsAuthenticated] = React.useState(false)
  const [authMode, setAuthMode] = React.useState<"login" | "register">("login")
  const [selectedDocId, setSelectedDocId] = React.useState<string | null>(null)
  const [isLoading, setIsLoading] = React.useState(true)

  // Simulate Cortex initialization
  React.useEffect(() => {
    const timer = setTimeout(() => {
      setIsLoading(false)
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
            isLoading={false}
          />
        )
      case "documents": 
        return (
          <KnowledgeBase 
            onSelectDoc={handleSelectDoc} 
            isLoading={false}
          />
        )
      case "query": return <AskSage />
      case "graph": return <Insights />
      case "search": return <GlobalSearch />
      case "settings": return <Settings />
      default: return <Dashboard onNavigate={handleNavigate} onSelectDoc={handleSelectDoc} />
    }
  }

  if (isLoading) {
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
        mode={authMode} 
        onSwitch={() => setAuthMode(authMode === "login" ? "register" : "login")}
        onSuccess={() => setIsAuthenticated(true)}
      />
    )
  }

  return (
    <MainLayout activeTab={activeTab} onTabChange={handleNavigate}>
      {renderContent()}
    </MainLayout>
  )
}

export default App;
