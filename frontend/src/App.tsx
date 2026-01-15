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

export function App() {
  const [activeTab, setActiveTab] = React.useState("dashboard")
  const [isAuthenticated, setIsAuthenticated] = React.useState(false)
  const [authMode, setAuthMode] = React.useState<"login" | "register">("login")
  const [selectedDocId, setSelectedDocId] = React.useState<string | null>(null)

  // Simple state-based routing logic
  const handleNavigate = (tab: string) => {
    setSelectedDocId(null)
    setActiveTab(tab)
  }

  const handleSelectDoc = (id: string) => {
    setSelectedDocId(id)
    setActiveTab("documents")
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

  const renderContent = () => {
    // Check for document detail view first
    if (activeTab === "documents" && selectedDocId) {
      return <DocumentDetail documentId={selectedDocId} onBack={() => setSelectedDocId(null)} />
    }

    switch (activeTab) {
      case "dashboard": return <Dashboard onNavigate={handleNavigate} onSelectDoc={handleSelectDoc} />
      case "documents": return <KnowledgeBase onSelectDoc={handleSelectDoc} />
      case "query": return <AskSage />
      case "graph": return <Insights />
      case "search": return <GlobalSearch />
      case "settings": return <Settings />
      default: return <Dashboard onNavigate={handleNavigate} onSelectDoc={handleSelectDoc} />
    }
  }

  return (
    <MainLayout activeTab={activeTab} onTabChange={handleNavigate}>
      {renderContent()}
      <p>asdasdas</p>
    </MainLayout>
  )
}

export default App;
