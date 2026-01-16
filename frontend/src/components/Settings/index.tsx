import * as React from "react"
import { 
  User, 
  Shield, 
  Bell, 
  Monitor, 
  Key, 
  Database, 
  Globe, 
  Cpu,
  Save,
  Trash2,
  ExternalLink,
  LogOut
} from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription, CardFooter } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { useAuth } from "@/providers/AuthProvider"

interface SettingsProps {
  onLogout?: () => void
}

export function Settings({ onLogout }: SettingsProps) {
  const [activeSection, setActiveSection] = React.useState("profile")
  const { user } = useAuth()

  const sections = [
    { id: "profile", label: "Profile", icon: User },
    { id: "security", label: "Security", icon: Shield },
    { id: "integrations", label: "Integrations", icon: Globe },
    { id: "notifications", label: "Notifications", icon: Bell },
    { id: "advanced", label: "Advanced AI", icon: Cpu },
  ]

  return (
    <div className="flex flex-col lg:flex-row gap-8 max-w-6xl mx-auto">
      {/* Sidebar Nav */}
      <div className="w-full lg:w-64 space-y-1">
        {sections.map((s) => (
          <button
            key={s.id}
            onClick={() => setActiveSection(s.id)}
            className={cn(
              "flex items-center w-full gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-all",
              activeSection === s.id ? "bg-primary text-primary-foreground shadow-lg shadow-primary/20" : "text-muted-foreground hover:bg-sidebar-accent/50 hover:text-foreground"
            )}
          >
            <s.icon className="w-4 h-4" />
            {s.label}
          </button>
        ))}
      </div>

      {/* Settings Content */}
      <div className="flex-1 space-y-8 animate-in fade-in slide-in-from-right-4 duration-500">
        {activeSection === "profile" && (
          <div className="space-y-6">
            <Card className="border-none bg-sidebar-accent/30 shadow-none">
              <CardHeader>
                <CardTitle>Personal Information</CardTitle>
                <CardDescription>Update your personal details and how others see you.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                   <div className="flex items-center gap-6">
                  <div className="relative group">
                    <div className="w-20 h-20 rounded-full bg-primary/20 flex items-center justify-center border-2 border-primary/30 group-hover:border-primary/60 transition-colors overflow-hidden">
                       <span className="text-2xl font-bold text-primary">{user?.name?.substring(0, 2).toUpperCase() || "U"}</span>
                       <div className="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 flex items-center justify-center transition-opacity cursor-pointer">
                          <Monitor className="w-5 h-5 text-white" />
                       </div>
                    </div>
                  </div>
                  <div className="space-y-1">
                    <h4 className="font-bold text-lg">{user?.name || "User"}</h4>
                    <p className="text-sm text-muted-foreground">{user?.email || "Not signed in"}</p>
                    <div className="flex gap-2 pt-2">
                       <Badge variant="secondary" className="bg-primary/10 text-primary border-none text-[10px] px-2">Free Plan</Badge>
                       <Badge variant="outline" className="text-[10px] border-border/50">{user?.role || "User"}</Badge>
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">Full Name</label>
                    <Input defaultValue={user?.name || ""} className="bg-background/50 border-border/50" />
                  </div>
                  <div className="space-y-2">
                    <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">Email Address</label>
                    <Input defaultValue={user?.email || ""} className="bg-background/50 border-border/50" />
                  </div>
                </div>
              </CardContent>
              <CardFooter className="bg-sidebar-accent/50 border-t border-border/30 px-6 py-4 rounded-b-xl flex justify-end">
                <Button className="gap-2 shadow-lg shadow-primary/20">
                   <Save className="w-4 h-4" />
                   Save Changes
                </Button>
              </CardFooter>
            </Card>

            <Card className="border-none bg-sidebar-accent/30 shadow-none overflow-hidden">
               <CardHeader className="pb-0">
                  <CardTitle className="text-destructive">Danger Zone</CardTitle>
                  <CardDescription>Irreversible actions for your account.</CardDescription>
               </CardHeader>
               <CardContent className="p-6 space-y-4">
                  {onLogout && (
                    <div className="flex items-center justify-between p-4 rounded-xl border border-border/40 bg-background/30">
                      <div>
                         <h5 className="font-bold text-sm">Sign Out</h5>
                         <p className="text-xs text-muted-foreground mt-1">Sign out of your account on this device.</p>
                      </div>
                      <Button variant="outline" size="sm" className="gap-2" onClick={onLogout}>
                         <LogOut className="w-4 h-4" />
                         Sign Out
                      </Button>
                    </div>
                  )}
                  <div className="flex items-center justify-between p-4 rounded-xl border border-destructive/20 bg-destructive/5">
                     <div>
                        <h5 className="font-bold text-sm">Delete Account</h5>
                        <p className="text-xs text-muted-foreground mt-1">Permanently delete all your documents and knowledge graph.</p>
                     </div>
                     <Button variant="destructive" size="sm" className="gap-2">
                        <Trash2 className="w-4 h-4" />
                        Delete
                     </Button>
                  </div>
               </CardContent>
            </Card>
          </div>
        )}

        {activeSection === "integrations" && (
           <div className="space-y-6">
              <Card className="border-none bg-sidebar-accent/30 shadow-none">
                 <CardHeader>
                    <CardTitle>Connected Services</CardTitle>
                    <CardDescription>Manage third-party data sources and API integrations.</CardDescription>
                 </CardHeader>
                 <CardContent className="space-y-4">
                    {[
                       { name: "Tavily Search", status: "Connected", desc: "Used for real-time web context retrieval.", icon: Globe },
                       { name: "Google Drive", status: "Not Connected", desc: "Sync documents directly from your cloud storage.", icon: Database },
                       { name: "Neo4j Enterprise", status: "Connected", desc: "External knowledge graph hosting.", icon: Key },
                    ].map((item, i) => (
                       <div key={i} className="flex items-center justify-between p-4 rounded-xl border border-border/40 bg-background/30 group hover:border-primary/50 transition-colors">
                          <div className="flex items-center gap-4">
                             <div className="w-10 h-10 rounded-lg bg-sidebar-accent/50 flex items-center justify-center">
                                <item.icon className="w-5 h-5 text-muted-foreground" />
                             </div>
                             <div>
                                <h5 className="font-bold text-sm">{item.name}</h5>
                                <p className="text-xs text-muted-foreground">{item.desc}</p>
                             </div>
                          </div>
                          <div className="flex items-center gap-3">
                             <Badge variant={item.status === "Connected" ? "secondary" : "outline"} className={cn(
                                "text-[10px] border-none",
                                item.status === "Connected" ? "bg-emerald-500/10 text-emerald-500" : "bg-muted text-muted-foreground"
                             )}>
                                {item.status}
                             </Badge>
                             <Button variant="ghost" size="icon" className="w-8 h-8 opacity-0 group-hover:opacity-100 transition-opacity">
                                <ExternalLink className="w-4 h-4" />
                             </Button>
                          </div>
                       </div>
                    ))}
                 </CardContent>
              </Card>
           </div>
        )}

        {activeSection === "advanced" && (
           <Card className="border-none bg-sidebar-accent/30 shadow-none">
              <CardHeader>
                 <CardTitle>AI Model Configuration</CardTitle>
                 <CardDescription>Fine-tune the SAGE engine behavior and model selection.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                 <div className="space-y-4">
                    <div className="flex items-center justify-between">
                       <div className="space-y-0.5">
                          <label className="text-sm font-bold">Hybrid Search Weighting</label>
                          <p className="text-xs text-muted-foreground">Balance between vector similarity and graph relationships.</p>
                       </div>
                       <Badge variant="secondary" className="bg-primary text-primary-foreground">Balanced</Badge>
                    </div>
                    <div className="h-2 w-full bg-background rounded-full overflow-hidden flex">
                       <div className="h-full bg-blue-500 w-[60%]" />
                       <div className="h-full bg-purple-500 w-[40%]" />
                    </div>
                    <div className="flex justify-between text-[10px] text-muted-foreground uppercase font-mono">
                       <span>Vector: 60%</span>
                       <span>Graph: 40%</span>
                    </div>
                 </div>

                 <div className="pt-6 border-t border-border/30 space-y-4">
                    <div className="flex items-center justify-between">
                       <div className="space-y-0.5">
                          <label className="text-sm font-bold">Deep Reasoning Mode</label>
                          <p className="text-xs text-muted-foreground">Increases LLM multi-step reasoning steps for complex graph queries.</p>
                       </div>
                       <Switch />
                    </div>
                    <div className="flex items-center justify-between">
                       <div className="space-y-0.5">
                          <label className="text-sm font-bold">Automatic Entity Reconciliation</label>
                          <p className="text-xs text-muted-foreground">Auto-merge duplicate nodes across different document types.</p>
                       </div>
                       <Switch defaultChecked />
                    </div>
                 </div>
              </CardContent>
           </Card>
        )}
      </div>
    </div>
  )
}
