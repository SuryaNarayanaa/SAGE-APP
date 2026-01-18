import { 
  LayoutDashboard, 
  Settings, 
  HelpCircle,
  LogOut,
  ChevronLeft,
  ChevronRight,
  Search,
  User,
  Zap,
  Layers,
  Box,
  PlayCircle,
  MessageCircle
} from "lucide-react"
import { cn } from "@/lib/utils"
import { Button } from "@/components/ui/button"
import { SageLogo } from "@/components/ui/icons"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { useAuth } from "@/providers/AuthProvider"
import { useNavigate, useLocation } from "react-router-dom"

interface SidebarProps {
  className?: string
  collapsed?: boolean
  onToggle?: () => void
}

export function Sidebar({ 
  className, 
  collapsed = false, 
  onToggle
}: SidebarProps) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  
  const navItems = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard, path: "/" },
    { id: "documents", label: "Knowledge Base", icon: Layers, path: "/documents" },
    { id: "query", label: "Neural Query", icon: Zap, path: "/ask" },
    { id: "graph", label: "Graph Cortex", icon: Box, path: "/insights" },
    { id: "search", label: "Global Search", icon: Search, path: "/search" },
  ]

  const secondaryItems = [
    { id: "settings", label: "System Config", icon: Settings, path: "/settings" },
    { id: "help", label: "Help Center", icon: HelpCircle, path: "/help" },
    { id: "tutorials", label: "Tutorials", icon: PlayCircle, path: "/tutorials" },
    { id: "support", label: "Support", icon: MessageCircle, path: "/support" },
  ]

  const isActive = (path: string) => {
    if (path === "/") return location.pathname === "/"
    return location.pathname.startsWith(path)
  }

  return (
    <aside 
      className={cn(
        "flex flex-col h-screen border-r border-border/60 bg-background/50 backdrop-blur-xl transition-all duration-300 ease-out-expo z-20 relative",
        collapsed ? "w-[80px]" : "w-[280px]",
        className
      )}
    >
      {/* Decorative Gradient Line */}
      <div className="absolute top-0 right-0 w-[1px] h-full bg-gradient-to-b from-primary/0 via-primary/20 to-primary/0" />

      {/* Brand Header */}
      <div className="flex items-center h-20 px-6 shrink-0 relative">
        <div className={cn(
          "flex items-center gap-4 transition-all duration-300",
          collapsed ? "justify-center w-full" : ""
        )}>
          <div className="relative group cursor-pointer" onClick={() => navigate("/")}>
            <div className="absolute -inset-2 bg-primary/20 rounded-full blur-md opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
            <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-gradient-to-br from-primary/10 to-primary/5 border border-primary/20 text-primary shadow-[0_0_15px_rgba(var(--primary),0.1)] relative z-10">
              <SageLogo className="w-6 h-6" />
            </div>
          </div>
          
          <div className={cn(
            "flex flex-col transition-all duration-300 overflow-hidden cursor-pointer",
            collapsed ? "w-0 opacity-0 absolute" : "w-auto opacity-100"
          )} onClick={() => navigate("/")}>
            <span className="text-lg font-bold tracking-tight leading-none font-sans">SAGE</span>
            <span className="text-[10px] text-muted-foreground font-mono uppercase tracking-widest mt-1">Enterprise AI</span>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <div className="flex-1 flex flex-col gap-8 px-4 py-6 overflow-y-auto overflow-x-hidden">
        <div className="space-y-1">
          <div className={cn(
            "text-[10px] uppercase tracking-widest text-muted-foreground/50 font-bold mb-3 px-3 font-mono transition-opacity duration-300",
            collapsed ? "opacity-0 h-0 mb-0" : "opacity-100"
          )}>
            Main Module
          </div>
          {navItems.map((item, i) => (
            <button
              key={item.id}
              onClick={() => navigate(item.path)}
              className={cn(
                "flex items-center w-full gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all group relative overflow-hidden",
                isActive(item.path) 
                  ? "text-primary bg-primary/5" 
                  : "text-muted-foreground hover:text-foreground hover:bg-muted/30"
              )}
              style={{ animationDelay: `${i * 50}ms` }}
            >
              {isActive(item.path) && (
                <div className="absolute left-0 top-0 bottom-0 w-[2px] bg-primary shadow-[0_0_10px_var(--primary)]" />
              )}
              
              <item.icon className={cn(
                "w-5 h-5 shrink-0 transition-all duration-300",
                isActive(item.path) ? "text-primary drop-shadow-[0_0_5px_rgba(var(--primary),0.5)]" : "text-muted-foreground group-hover:text-foreground"
              )} />
              
              <span className={cn(
                "truncate transition-all duration-300 font-sans",
                collapsed ? "opacity-0 w-0 translate-x-4" : "opacity-100 translate-x-0"
              )}>
                {item.label}
              </span>
            </button>
          ))}
        </div>

        <div className="mt-auto space-y-1">
          <div className={cn(
            "text-[10px] uppercase tracking-widest text-muted-foreground/50 font-bold mb-3 px-3 font-mono transition-opacity duration-300",
            collapsed ? "opacity-0 h-0 mb-0" : "opacity-100"
          )}>
            System
          </div>
          {secondaryItems.map((item) => (
            <button
              key={item.id}
              onClick={() => navigate(item.path)}
              className={cn(
                "flex items-center w-full gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all group",
                isActive(item.path)
                  ? "text-primary bg-primary/5"
                  : "text-muted-foreground hover:text-foreground hover:bg-muted/30"
              )}
            >
              <item.icon className={cn(
                "w-5 h-5 shrink-0 group-hover:rotate-12 transition-all duration-300",
                isActive(item.path) ? "text-primary" : "text-muted-foreground"
              )} />
              <span className={cn(
                "truncate transition-all duration-300",
                collapsed ? "opacity-0 w-0 translate-x-4" : "opacity-100 translate-x-0"
              )}>
                {item.label}
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* User Footer */}
      <div className="p-4 border-t border-border/40 mt-auto backdrop-blur-md bg-background/30">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button className={cn(
              "flex items-center gap-3 w-full p-2 rounded-xl hover:bg-white/5 transition-all outline-none group border border-transparent hover:border-white/5",
              collapsed ? "justify-center" : ""
            )}>
              <div className="relative">
                <div className="w-9 h-9 rounded-lg bg-gradient-to-tr from-secondary to-muted flex items-center justify-center shrink-0 shadow-inner">
                  <User className="w-4 h-4 text-foreground/70" />
                </div>
                <div className="absolute -bottom-1 -right-1 w-3 h-3 bg-emerald-500 rounded-full border-2 border-background shadow-sm" />
              </div>
              
              <div className={cn(
                "flex flex-col items-start text-left overflow-hidden transition-all duration-300",
                collapsed ? "w-0 opacity-0" : "w-full opacity-100"
              )}>
                <span className="text-xs font-bold truncate tracking-tight">{user?.name || "Guest"}</span>
                <span className="text-[10px] text-muted-foreground truncate font-mono">ID: {user?.id?.slice(-6) || "------"}</span>
              </div>
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-60 p-2 bg-background/80 backdrop-blur-xl border-border/50" sideOffset={10} side="right">
            <DropdownMenuLabel className="text-xs font-mono uppercase tracking-widest text-muted-foreground/70">Account</DropdownMenuLabel>
            <DropdownMenuSeparator className="bg-border/50" />
            <DropdownMenuItem className="focus:bg-primary/10 focus:text-primary cursor-pointer">Profile Settings</DropdownMenuItem>
            <DropdownMenuItem className="focus:bg-primary/10 focus:text-primary cursor-pointer">Billing & Usage</DropdownMenuItem>
            <DropdownMenuSeparator className="bg-border/50" />
            <DropdownMenuItem className="text-destructive focus:bg-destructive/10 focus:text-destructive cursor-pointer" onClick={() => navigate("/settings")}>
              <LogOut className="w-4 h-4 mr-2" />
              Disconnect
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
        
        <div className="absolute -right-3 top-1/2 -translate-y-1/2 opacity-0 group-hover:opacity-100 transition-opacity">
           <Button 
             variant="outline" 
             size="icon" 
             className="h-6 w-6 rounded-full bg-background border-border shadow-md"
             onClick={onToggle}
           >
              {collapsed ? <ChevronRight className="w-3 h-3" /> : <ChevronLeft className="w-3 h-3" />}
           </Button>
        </div>
      </div>
    </aside>
  )
}
