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
  LogOut,
  Eye,
  EyeOff,
  Check,
  X,
  Loader2,
  Zap,
  AlertCircle,
  RefreshCw,
  Users,
  CreditCard,
} from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription, CardFooter } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { useAuth } from "@/providers/AuthProvider"
import { 
  useLLMStatus, 
  useOpenRouterModels, 
  useFreeOpenRouterModels,
  useValidateOpenRouterKey,
  useTestGeneration 
} from "@/hooks/useAPI"
import { useMutation, useQuery } from "convex/react"
import { api } from "../../../../convex/_generated/api"
import type { Id } from "../../../../convex/_generated/dataModel"
import { ErrorBoundary } from "@/components/ui/error-boundary"
import { TeamSettings } from "./TeamSettings"
import { APIKeySettings } from "./APIKeySettings"
import { BillingSettings } from "./BillingSettings"

interface SettingsProps {
  onLogout?: () => void
}

export function Settings({ onLogout }: SettingsProps) {
  const [activeSection, setActiveSection] = React.useState("profile")
  const { user } = useAuth()

  // Get user's workspace for team settings
  const convexId = React.useMemo(() => {
    const id = user?.convexId;
    if (typeof id === 'string' && id.length > 10 && !id.includes('user_')) {
      return id as Id<"users">;
    }
    return undefined;
  }, [user?.convexId]);

  const workspace = useQuery(
    api.workspaces.getCurrent,
    convexId ? { userId: convexId } : "skip"
  )

  const sections = [
    { id: "profile", label: "Profile", icon: User },
    { id: "team", label: "Team", icon: Users },
    { id: "billing", label: "Billing", icon: CreditCard },
    { id: "llm", label: "AI Models", icon: Zap },
    { id: "apikeys", label: "API Keys", icon: Key },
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
          <ProfileSection user={user} onLogout={onLogout} />
        )}

        {activeSection === "team" && (
          <ErrorBoundary>
            <TeamSettings workspaceId={workspace?._id} />
          </ErrorBoundary>
        )}

        {activeSection === "billing" && (
          <ErrorBoundary>
            <BillingSettings />
          </ErrorBoundary>
        )}

        {activeSection === "llm" && (
          <ErrorBoundary>
            <LLMConfigSection user={user} />
          </ErrorBoundary>
        )}

        {activeSection === "apikeys" && (
          <ErrorBoundary>
            <APIKeySettings />
          </ErrorBoundary>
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

// ============================================================================
// PROFILE SECTION
// ============================================================================

function ProfileSection({ user, onLogout }: { user: any; onLogout?: () => void }) {
  return (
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
  )
}

// ============================================================================
// LLM CONFIGURATION SECTION
// ============================================================================

function LLMConfigSection({ user }: { user: any }) {
  const { status: llmStatus, isLoading: statusLoading, refresh: refreshStatus } = useLLMStatus()
  const { popularModels } = useOpenRouterModels()
  const { freeModels, fetchFreeModels, isLoading: freeModelsLoading, error: freeModelsError } = useFreeOpenRouterModels()
  const { validateKey, isValidating, validationResult } = useValidateOpenRouterKey()
  const { testGeneration, isTesting, testResult } = useTestGeneration()

  // Safely extract and validate convexId - must be a valid Convex ID format
  const convexId = React.useMemo(() => {
    const id = user?.convexId;
    // Validate it looks like a valid Convex ID (format: table:id)
    // Convex IDs typically look like: "jd72hs8sjw2k4n3h" or similar
    if (typeof id === 'string' && id.length > 10 && !id.includes('user_')) {
      return id as Id<"users">;
    }
    return undefined;
  }, [user?.convexId]);

  // Convex queries/mutations for user preferences
  // Only query if we have a valid convexId
  const userPrefs = useQuery(
    api.users.getUserLLMPreferences, 
    convexId ? { userId: convexId } : "skip"
  )
  const savePrefs = useMutation(api.users.saveUserLLMPreferences)
  const deleteKey = useMutation(api.users.deleteUserOpenRouterKey)

  // Local state
  const [apiKey, setApiKey] = React.useState("")
  const [showApiKey, setShowApiKey] = React.useState(false)
  const [selectedModel, setSelectedModel] = React.useState("deepseek/deepseek-r1-0528:free")
  const [isSaving, setIsSaving] = React.useState(false)
  const [saveMessage, setSaveMessage] = React.useState<{ type: "success" | "error"; text: string } | null>(null)

  // Update selected model from user prefs
  React.useEffect(() => {
    if (userPrefs?.openrouterModel) {
      setSelectedModel(userPrefs.openrouterModel)
    }
  }, [userPrefs])

  // Fetch free models when API key is validated successfully
  React.useEffect(() => {
    if (validationResult?.valid && apiKey.trim()) {
      fetchFreeModels(apiKey)
    }
  }, [validationResult?.valid, apiKey, fetchFreeModels])

  const handleValidateKey = async () => {
    if (!apiKey.trim()) return
    await validateKey(apiKey)
    // Free models will be fetched automatically via the useEffect above
  }

  const handleTestGeneration = async () => {
    if (!apiKey.trim()) return
    await testGeneration(apiKey, selectedModel)
  }

  const handleSavePreferences = async () => {
    if (!convexId) {
      setSaveMessage({ type: "error", text: "Convex sync required to save preferences" })
      return
    }
    setIsSaving(true)
    setSaveMessage(null)
    
    try {
      await savePrefs({
        userId: convexId,
        openrouterApiKey: apiKey || undefined,
        openrouterModel: selectedModel,
        preferredProvider: "openrouter",
      })
      setSaveMessage({ type: "success", text: "Preferences saved successfully!" })
      setApiKey("") // Clear the input after saving
    } catch (error) {
      setSaveMessage({ type: "error", text: "Failed to save preferences" })
    } finally {
      setIsSaving(false)
    }
  }

  const handleDeleteKey = async () => {
    if (!convexId) return
    try {
      await deleteKey({ userId: convexId })
      setSaveMessage({ type: "success", text: "API key deleted" })
    } catch (error) {
      setSaveMessage({ type: "error", text: "Failed to delete API key" })
    }
  }

  return (
    <div className="space-y-6">
      {/* Provider Status Card */}
      <Card className="border-none bg-sidebar-accent/30 shadow-none">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Zap className="w-5 h-5 text-primary" />
                LLM Provider Status
              </CardTitle>
              <CardDescription>Current status of AI model providers.</CardDescription>
            </div>
            <Button variant="ghost" size="icon" onClick={refreshStatus} disabled={statusLoading}>
              <RefreshCw className={cn("w-4 h-4", statusLoading && "animate-spin")} />
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {statusLoading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
            </div>
          ) : llmStatus ? (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <ProviderStatusCard
                name="OpenRouter"
                available={llmStatus.openrouter?.available}
                model={llmStatus.openrouter?.model}
                isPrimary={llmStatus.primary === "openrouter"}
                description="DeepSeek R1, Claude, GPT-4, etc."
              />
              <ProviderStatusCard
                name="Google Gemini"
                available={llmStatus.gemini?.available}
                model={llmStatus.gemini?.model}
                isPrimary={llmStatus.primary === "gemini"}
                description="Fallback 1"
              />
              <ProviderStatusCard
                name="Ollama"
                available={llmStatus.ollama?.available}
                model={llmStatus.ollama?.model}
                isPrimary={llmStatus.primary === "ollama"}
                description="Local fallback"
              />
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">Failed to load provider status.</p>
          )}
        </CardContent>
      </Card>

      {/* OpenRouter Configuration */}
      <Card className="border-none bg-sidebar-accent/30 shadow-none">
        <CardHeader>
          <CardTitle>OpenRouter Configuration</CardTitle>
          <CardDescription>
            Configure your own OpenRouter API key to use premium models or your own credits.
            Your key is encrypted and stored securely.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {/* Current Status */}
          {userPrefs?.hasOpenRouterKey && (
            <div className="flex items-center justify-between p-4 rounded-xl border border-emerald-500/20 bg-emerald-500/5">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-emerald-500/10 flex items-center justify-center">
                  <Check className="w-4 h-4 text-emerald-500" />
                </div>
                <div>
                  <h5 className="font-bold text-sm">API Key Configured</h5>
                  <p className="text-xs text-muted-foreground">
                    Model: {userPrefs.openrouterModel || "Default"}
                  </p>
                </div>
              </div>
              <Button variant="outline" size="sm" className="gap-2 text-destructive" onClick={handleDeleteKey}>
                <Trash2 className="w-4 h-4" />
                Remove Key
              </Button>
            </div>
          )}

          {/* API Key Input */}
          <div className="space-y-2">
            <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
              OpenRouter API Key
            </label>
            <div className="flex gap-2">
              <div className="relative flex-1">
                <Input
                  type={showApiKey ? "text" : "password"}
                  placeholder="sk-or-v1-..."
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  className="bg-background/50 border-border/50 pr-10 font-mono text-sm"
                />
                <button
                  type="button"
                  onClick={() => setShowApiKey(!showApiKey)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  {showApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              <Button
                variant="outline"
                onClick={handleValidateKey}
                disabled={!apiKey.trim() || isValidating}
              >
                {isValidating ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  "Validate"
                )}
              </Button>
            </div>
            <p className="text-xs text-muted-foreground">
              Get your API key from{" "}
              <a
                href="https://openrouter.ai/keys"
                target="_blank"
                rel="noopener noreferrer"
                className="text-primary hover:underline"
              >
                openrouter.ai/keys
              </a>
            </p>

            {/* Validation Result */}
            {validationResult && (
              <div className={cn(
                "flex items-center gap-2 p-3 rounded-lg text-sm",
                validationResult.valid 
                  ? "bg-emerald-500/10 text-emerald-500" 
                  : "bg-destructive/10 text-destructive"
              )}>
                {validationResult.valid ? (
                  <>
                    <Check className="w-4 h-4" />
                    Valid key! Access to {validationResult.model_count} models.
                  </>
                ) : (
                  <>
                    <X className="w-4 h-4" />
                    {validationResult.error || "Invalid API key"}
                  </>
                )}
              </div>
            )}
          </div>

          {/* Model Selection */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                Preferred Model (Free Models Only)
              </label>
              {freeModelsLoading && (
                <span className="text-xs text-muted-foreground flex items-center gap-1">
                  <Loader2 className="w-3 h-3 animate-spin" />
                  Loading models...
                </span>
              )}
            </div>
            
            {/* Show instruction if no API key validated yet */}
            {!validationResult?.valid && freeModels.length === 0 && (
              <p className="text-xs text-muted-foreground bg-sidebar-accent/50 p-3 rounded-lg">
                Enter and validate your OpenRouter API key above to see all available free models.
              </p>
            )}

            {/* Error message */}
            {freeModelsError && (
              <p className="text-xs text-destructive bg-destructive/10 p-3 rounded-lg">
                {freeModelsError}
              </p>
            )}

            {/* Model dropdown - show free models if available, otherwise show popular models */}
            <select
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="w-full h-10 px-3 rounded-md border border-border/50 bg-background/50 text-sm"
            >
              {freeModels.length > 0 ? (
                // Show dynamically fetched free models from OpenRouter
                <>
                  <optgroup label={`Free Models (${freeModels.length} available)`}>
                    {freeModels.map((model) => (
                      <option key={model.id} value={model.id}>
                        {model.name}
                        {model.context_length ? ` (${Math.round(model.context_length / 1000)}K ctx)` : ''}
                      </option>
                    ))}
                  </optgroup>
                </>
              ) : (
                // Fallback to popular models if free models not loaded
                <>
                  <optgroup label="Popular Free Models">
                    {popularModels
                      .filter((m) => m.id.includes(":free"))
                      .map((model) => (
                        <option key={model.id} value={model.id}>
                          {model.name}
                        </option>
                      ))}
                  </optgroup>
                </>
              )}
            </select>
            
            {freeModels.length > 0 && (
              <p className="text-xs text-muted-foreground">
                {freeModels.length} free models available. All models have $0 pricing for both prompts and completions.
              </p>
            )}
          </div>

          {/* Test Generation */}
          <div className="space-y-2">
            <Button
              variant="outline"
              onClick={handleTestGeneration}
              disabled={!apiKey.trim() || isTesting}
              className="gap-2"
            >
              {isTesting ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Zap className="w-4 h-4" />
              )}
              Test Generation
            </Button>

            {testResult && (
              <div className={cn(
                "p-4 rounded-lg text-sm",
                testResult.success 
                  ? "bg-sidebar-accent/50 border border-border/30" 
                  : "bg-destructive/10 text-destructive"
              )}>
                {testResult.success ? (
                  <div className="space-y-2">
                    <div className="flex items-center gap-2 text-emerald-500">
                      <Check className="w-4 h-4" />
                      <span className="font-medium">Generation successful!</span>
                    </div>
                    <p className="text-muted-foreground">{testResult.response}</p>
                  </div>
                ) : (
                  <div className="flex items-center gap-2">
                    <AlertCircle className="w-4 h-4" />
                    {testResult.error || "Generation failed"}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Save Message */}
          {saveMessage && (
            <div className={cn(
              "flex items-center gap-2 p-3 rounded-lg text-sm",
              saveMessage.type === "success" 
                ? "bg-emerald-500/10 text-emerald-500" 
                : "bg-destructive/10 text-destructive"
            )}>
              {saveMessage.type === "success" ? (
                <Check className="w-4 h-4" />
              ) : (
                <AlertCircle className="w-4 h-4" />
              )}
              {saveMessage.text}
            </div>
          )}
        </CardContent>
        <CardFooter className="bg-sidebar-accent/50 border-t border-border/30 px-6 py-4 rounded-b-xl flex justify-end">
          <Button
            className="gap-2 shadow-lg shadow-primary/20"
            onClick={handleSavePreferences}
            disabled={isSaving || !convexId}
          >
            {isSaving ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Save className="w-4 h-4" />
            )}
            Save Preferences
          </Button>
        </CardFooter>
      </Card>
    </div>
  )
}

// ============================================================================
// HELPER COMPONENTS
// ============================================================================

function ProviderStatusCard({
  name,
  available,
  model,
  isPrimary,
  description,
}: {
  name: string
  available: boolean
  model?: string
  isPrimary: boolean
  description: string
}) {
  return (
    <div className={cn(
      "p-4 rounded-xl border",
      isPrimary 
        ? "border-primary/30 bg-primary/5" 
        : available 
          ? "border-border/40 bg-background/30" 
          : "border-border/20 bg-muted/20"
    )}>
      <div className="flex items-center justify-between mb-2">
        <h5 className="font-bold text-sm">{name}</h5>
        <Badge 
          variant={available ? "secondary" : "outline"} 
          className={cn(
            "text-[10px] border-none",
            available 
              ? isPrimary 
                ? "bg-primary text-primary-foreground" 
                : "bg-emerald-500/10 text-emerald-500"
              : "bg-muted text-muted-foreground"
          )}
        >
          {isPrimary ? "Primary" : available ? "Available" : "Unavailable"}
        </Badge>
      </div>
      <p className="text-xs text-muted-foreground">{description}</p>
      {model && (
        <p className="text-xs font-mono mt-2 text-foreground/70 truncate">
          {model}
        </p>
      )}
    </div>
  )
}
