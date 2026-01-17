import * as React from "react"
import { Sidebar } from "./Sidebar"
import { Search, Bell, Moon, Sun, Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useLocation, useNavigate } from "react-router-dom"

interface MainLayoutProps {
  children: React.ReactNode
}

export function MainLayout({ children }: MainLayoutProps) {
  const [collapsed, setCollapsed] = React.useState(false)
  const [theme, setTheme] = React.useState<"light" | "dark">("dark")
  const [searchQuery, setSearchQuery] = React.useState("")
  const location = useLocation()
  const navigate = useNavigate()

  // Sync search input with URL
  React.useEffect(() => {
    const params = new URLSearchParams(location.search)
    const q = params.get("q")
    if (q) setSearchQuery(q)
    else if (location.pathname !== "/search") setSearchQuery("")
  }, [location])

  const handleSearch = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && searchQuery.trim()) {
      navigate(`/search?q=${encodeURIComponent(searchQuery)}`)
    }
  }

  const toggleTheme = () => {
    const newTheme = theme === "light" ? "dark" : "light"
    setTheme(newTheme)
    if (typeof document !== 'undefined') {
      document.documentElement.classList.toggle("dark", newTheme === "dark")
    }
  }

  // Map paths to display titles
  const getPageTitle = () => {
    const path = location.pathname
    if (path === "/") return "Overview"
    if (path === "/documents") return "Knowledge Base"
    if (path.startsWith("/documents/")) return "Document Detail"
    if (path === "/ask") return "Ask SAGE"
    if (path === "/insights") return "Network Insights"
    if (path === "/search") return "Global Search"
    if (path === "/settings") return "Settings"
    if (path === "/help") return "Support"
    return "SAGE"
  }

  return (
    <div className="flex h-screen bg-background overflow-hidden text-foreground selection:bg-primary/20">
      <Sidebar 
        collapsed={collapsed} 
        onToggle={() => setCollapsed(!collapsed)} 
      />
      
      <main className="flex-1 flex flex-col min-w-0 relative">
        {/* Minimal Header */}
        <header className="flex items-center justify-between h-16 px-8 border-b border-border/40 bg-background/80 backdrop-blur-md sticky top-0 z-10">
          <div className="flex items-center gap-4 flex-1">
            <h1 className="text-sm font-semibold tracking-tight text-foreground/90 transition-all">
              {getPageTitle()}
            </h1>
            
            {/* Divider */}
            <div className="h-4 w-px bg-border/60 mx-2 hidden md:block" />
            
            {/* Global Search Trigger */}
            <div className="relative max-w-sm w-full hidden md:block group">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-muted-foreground group-hover:text-foreground transition-colors" />
              <Input 
                placeholder="Search resources..." 
                className="pl-9 h-9 bg-muted/40 border-transparent focus-visible:bg-background focus-visible:ring-1 focus-visible:ring-primary/20 transition-all text-xs"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={handleSearch}
              />
              <div className="absolute right-3 top-1/2 -translate-y-1/2 flex items-center gap-1 pointer-events-none">
                <span className="text-[10px] text-muted-foreground bg-background border rounded px-1.5 py-0.5">⏎</span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Button variant="outline" size="sm" className="hidden sm:flex h-8 text-xs gap-2 border-dashed border-border/60 hover:border-primary/50 hover:bg-primary/5">
              <Plus className="w-3.5 h-3.5" />
              New Upload
            </Button>
            
            <div className="h-4 w-px bg-border/60 mx-1" />

            <Button variant="ghost" size="icon" className="h-8 w-8 relative text-muted-foreground hover:text-foreground">
              <Bell className="w-4 h-4" />
              <span className="absolute top-2 right-2.5 w-1.5 h-1.5 bg-primary rounded-full border border-background" />
            </Button>
            
            <Button variant="ghost" size="icon" className="h-8 w-8 text-muted-foreground hover:text-foreground" onClick={toggleTheme}>
              {theme === "light" ? (
                <Moon className="w-4 h-4" />
              ) : (
                <Sun className="w-4 h-4" />
              )}
            </Button>
          </div>
        </header>

        {/* Content Area */}
        <div className="flex-1 overflow-auto bg-background/50">
          <div className="max-w-[1600px] mx-auto p-8 animate-in fade-in slide-in-from-bottom-1 duration-500">
            {children}
          </div>
        </div>
      </main>
    </div>
  )
}
