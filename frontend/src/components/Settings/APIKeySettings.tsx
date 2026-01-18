/**
 * API Key Management Settings Component
 * 
 * Allows users to create, view, and manage their API keys for
 * external API access to SAGE.
 */

import * as React from "react"
import {
  Key,
  Plus,
  Copy,
  Trash2,
  MoreHorizontal,
  Eye,
  EyeOff,
  Check,
  AlertCircle,
  Loader2,
  Clock,
  Shield,
  Activity,
} from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import { Switch } from "@/components/ui/switch"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { cn } from "@/lib/utils"
import { useAuth } from "@/providers/AuthProvider"
import { useMutation, useQuery } from "convex/react"
import { api } from "../../../../convex/_generated/api"
import type { Id } from "../../../../convex/_generated/dataModel"

// Available API key scopes
const AVAILABLE_SCOPES = [
  { id: "read:documents", label: "Read Documents", description: "View documents and chunks" },
  { id: "write:documents", label: "Write Documents", description: "Upload and delete documents" },
  { id: "read:queries", label: "Read Queries", description: "View query history" },
  { id: "write:queries", label: "Write Queries", description: "Create new queries" },
  { id: "read:graph", label: "Read Graph", description: "Access knowledge graph" },
  { id: "admin:workspace", label: "Admin", description: "Full administrative access" },
]

export function APIKeySettings() {
  const { user } = useAuth()
  const convexId = user?.convexId as Id<"users"> | undefined

  // Query existing keys
  const apiKeys = useQuery(
    api.apiKeys.listUserKeys,
    convexId ? { userId: convexId } : "skip"
  )

  // State
  const [showCreateModal, setShowCreateModal] = React.useState(false)
  const [message, setMessage] = React.useState<{ type: "success" | "error"; text: string } | null>(null)

  if (!convexId) {
    return (
      <Card className="border-none bg-sidebar-accent/30 shadow-none">
        <CardContent className="flex items-center justify-center py-12">
          <p className="text-muted-foreground">Please sign in to manage API keys</p>
        </CardContent>
      </Card>
    )
  }

  return (
    <div className="space-y-6">
      <Card className="border-none bg-sidebar-accent/30 shadow-none">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Key className="w-5 h-5 text-primary" />
                API Keys
              </CardTitle>
              <CardDescription>
                Create and manage API keys for programmatic access to SAGE.
                Keep your keys secure and never share them publicly.
              </CardDescription>
            </div>
            <Button onClick={() => setShowCreateModal(true)} className="gap-2">
              <Plus className="w-4 h-4" />
              Create Key
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {/* Message */}
          {message && (
            <div
              className={cn(
                "flex items-center gap-2 p-3 rounded-lg text-sm mb-4",
                message.type === "success"
                  ? "bg-emerald-500/10 text-emerald-500"
                  : "bg-destructive/10 text-destructive"
              )}
            >
              {message.type === "success" ? (
                <Check className="w-4 h-4" />
              ) : (
                <AlertCircle className="w-4 h-4" />
              )}
              {message.text}
            </div>
          )}

          {/* API Keys List */}
          <div className="space-y-2">
            {apiKeys?.map((key) => (
              <APIKeyRow
                key={key.id}
                apiKey={key}
                userId={convexId}
                onMessage={setMessage}
              />
            ))}
          </div>

          {apiKeys?.length === 0 && (
            <div className="flex flex-col items-center justify-center py-12 text-muted-foreground">
              <Key className="w-12 h-12 mb-4 opacity-50" />
              <p>No API keys created yet</p>
              <p className="text-sm">Create a key to access SAGE programmatically</p>
            </div>
          )}

          {/* API Documentation Link */}
          <div className="mt-6 p-4 rounded-lg border border-border/40 bg-background/30">
            <h4 className="font-medium text-sm mb-2">Using API Keys</h4>
            <p className="text-xs text-muted-foreground mb-3">
              Include your API key in the Authorization header of your requests:
            </p>
            <code className="block p-3 rounded bg-sidebar-accent text-xs font-mono overflow-x-auto">
              Authorization: Bearer sage_xxxxxxxxxxxxxxxx
            </code>
          </div>
        </CardContent>
      </Card>

      {/* Create Key Modal */}
      <CreateKeyModal
        open={showCreateModal}
        onOpenChange={setShowCreateModal}
        userId={convexId}
        onMessage={setMessage}
      />
    </div>
  )
}

// ============================================================================
// API KEY ROW COMPONENT
// ============================================================================

interface APIKeyRowProps {
  apiKey: {
    id: Id<"apiKeys">
    name: string
    keyPrefix: string
    scopes: string[]
    isActive: boolean
    createdAt: number
    lastUsedAt?: number
    expiresAt?: number
  }
  userId: Id<"users">
  onMessage: (msg: { type: "success" | "error"; text: string } | null) => void
}

function APIKeyRow({ apiKey, userId, onMessage }: APIKeyRowProps) {
  const [isLoading, setIsLoading] = React.useState(false)

  const revokeKey = useMutation(api.apiKeys.revokeKey)
  const deleteKey = useMutation(api.apiKeys.deleteKey)

  const handleRevoke = async () => {
    if (!confirm("Revoke this API key? It will no longer work.")) return

    setIsLoading(true)
    try {
      await revokeKey({ keyId: apiKey.id, userId })
      onMessage({ type: "success", text: "API key revoked" })
    } catch (error: any) {
      onMessage({ type: "error", text: error.message || "Failed to revoke key" })
    } finally {
      setIsLoading(false)
    }
  }

  const handleDelete = async () => {
    if (!confirm("Delete this API key permanently?")) return

    setIsLoading(true)
    try {
      await deleteKey({ keyId: apiKey.id, userId })
      onMessage({ type: "success", text: "API key deleted" })
    } catch (error: any) {
      onMessage({ type: "error", text: error.message || "Failed to delete key" })
    } finally {
      setIsLoading(false)
    }
  }

  const formatDate = (timestamp: number) => {
    return new Date(timestamp).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    })
  }

  const isExpired = apiKey.expiresAt && apiKey.expiresAt < Date.now()

  return (
    <div
      className={cn(
        "flex items-center justify-between p-4 rounded-xl border bg-background/30 group transition-colors",
        apiKey.isActive && !isExpired
          ? "border-border/40 hover:border-primary/30"
          : "border-destructive/20 bg-destructive/5"
      )}
    >
      <div className="flex items-center gap-4">
        <div
          className={cn(
            "w-10 h-10 rounded-lg flex items-center justify-center",
            apiKey.isActive && !isExpired
              ? "bg-primary/10"
              : "bg-destructive/10"
          )}
        >
          <Key
            className={cn(
              "w-5 h-5",
              apiKey.isActive && !isExpired
                ? "text-primary"
                : "text-destructive"
            )}
          />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <h5 className="font-bold text-sm">{apiKey.name}</h5>
            {!apiKey.isActive && (
              <Badge variant="destructive" className="text-[10px]">
                Revoked
              </Badge>
            )}
            {isExpired && (
              <Badge variant="destructive" className="text-[10px]">
                Expired
              </Badge>
            )}
          </div>
          <div className="flex items-center gap-4 text-xs text-muted-foreground">
            <code className="font-mono">{apiKey.keyPrefix}...</code>
            <span className="flex items-center gap-1">
              <Clock className="w-3 h-3" />
              Created {formatDate(apiKey.createdAt)}
            </span>
            {apiKey.lastUsedAt && (
              <span className="flex items-center gap-1">
                <Activity className="w-3 h-3" />
                Last used {formatDate(apiKey.lastUsedAt)}
              </span>
            )}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div className="flex flex-wrap gap-1 max-w-xs">
          {apiKey.scopes.slice(0, 3).map((scope) => (
            <Badge
              key={scope}
              variant="secondary"
              className="text-[10px] border-none"
            >
              {scope.split(":")[0]}
            </Badge>
          ))}
          {apiKey.scopes.length > 3 && (
            <Badge variant="secondary" className="text-[10px] border-none">
              +{apiKey.scopes.length - 3}
            </Badge>
          )}
        </div>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="w-8 h-8 opacity-0 group-hover:opacity-100 transition-opacity"
              disabled={isLoading}
            >
              {isLoading ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <MoreHorizontal className="w-4 h-4" />
              )}
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            {apiKey.isActive && (
              <>
                <DropdownMenuItem onClick={handleRevoke}>
                  <Shield className="w-4 h-4 mr-2" />
                  Revoke Key
                </DropdownMenuItem>
                <DropdownMenuSeparator />
              </>
            )}
            <DropdownMenuItem
              onClick={handleDelete}
              className="text-destructive focus:text-destructive"
            >
              <Trash2 className="w-4 h-4 mr-2" />
              Delete Permanently
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </div>
  )
}

// ============================================================================
// CREATE KEY MODAL COMPONENT
// ============================================================================

interface CreateKeyModalProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  userId: Id<"users">
  onMessage: (msg: { type: "success" | "error"; text: string } | null) => void
}

function CreateKeyModal({ open, onOpenChange, userId, onMessage }: CreateKeyModalProps) {
  const [name, setName] = React.useState("")
  const [selectedScopes, setSelectedScopes] = React.useState<string[]>([
    "read:documents",
    "read:queries",
  ])
  const [expiresIn, setExpiresIn] = React.useState<string>("never")
  const [isLoading, setIsLoading] = React.useState(false)
  const [newKey, setNewKey] = React.useState<string | null>(null)
  const [copied, setCopied] = React.useState(false)

  const createKey = useMutation(api.apiKeys.createKey)

  // Generate a random API key (client-side for demo - in production this would be on backend)
  const generateApiKey = (): string => {
    const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    let key = "sage_"
    for (let i = 0; i < 40; i++) {
      key += chars.charAt(Math.floor(Math.random() * chars.length))
    }
    return key
  }

  // Hash the key (simple hash for demo - in production use SHA-256)
  const hashKey = (key: string): string => {
    let hash = 0
    for (let i = 0; i < key.length; i++) {
      const char = key.charCodeAt(i)
      hash = (hash << 5) - hash + char
      hash = hash & hash
    }
    return Math.abs(hash).toString(16).padStart(16, "0")
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim() || selectedScopes.length === 0) return

    setIsLoading(true)
    setNewKey(null)

    try {
      // Generate the key
      const apiKey = generateApiKey()
      const keyHash = hashKey(apiKey)
      const keyPrefix = apiKey.substring(0, 12)

      // Calculate expiration
      let expiresAt: number | undefined
      if (expiresIn === "30d") {
        expiresAt = Date.now() + 30 * 24 * 60 * 60 * 1000
      } else if (expiresIn === "90d") {
        expiresAt = Date.now() + 90 * 24 * 60 * 60 * 1000
      } else if (expiresIn === "1y") {
        expiresAt = Date.now() + 365 * 24 * 60 * 60 * 1000
      }

      // Create the key in Convex
      await createKey({
        userId,
        name: name.trim(),
        keyHash,
        keyPrefix,
        scopes: selectedScopes,
        expiresAt,
      })

      // Show the generated key
      setNewKey(apiKey)
      onMessage({ type: "success", text: "API key created successfully" })
    } catch (error: any) {
      onMessage({ type: "error", text: error.message || "Failed to create key" })
    } finally {
      setIsLoading(false)
    }
  }

  const handleCopyKey = () => {
    if (newKey) {
      navigator.clipboard.writeText(newKey)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    }
  }

  const handleClose = () => {
    onOpenChange(false)
    setName("")
    setSelectedScopes(["read:documents", "read:queries"])
    setExpiresIn("never")
    setNewKey(null)
    setCopied(false)
  }

  const toggleScope = (scopeId: string) => {
    setSelectedScopes((prev) =>
      prev.includes(scopeId)
        ? prev.filter((s) => s !== scopeId)
        : [...prev, scopeId]
    )
  }

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Key className="w-5 h-5 text-primary" />
            {newKey ? "API Key Created" : "Create API Key"}
          </DialogTitle>
          <DialogDescription>
            {newKey
              ? "Copy your API key now. You won't be able to see it again!"
              : "Create a new API key for programmatic access."}
          </DialogDescription>
        </DialogHeader>

        {newKey ? (
          <div className="space-y-4">
            <div className="p-4 rounded-lg bg-amber-500/10 border border-amber-500/20">
              <div className="flex items-center gap-2 text-amber-600 mb-2">
                <AlertCircle className="w-4 h-4" />
                <span className="font-medium text-sm">Save your key now!</span>
              </div>
              <p className="text-xs text-muted-foreground">
                This is the only time you'll see this key. Store it securely.
              </p>
            </div>

            <div className="space-y-2">
              <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                Your API Key
              </label>
              <div className="flex gap-2">
                <Input
                  value={newKey}
                  readOnly
                  className="font-mono text-sm"
                />
                <Button
                  variant="outline"
                  onClick={handleCopyKey}
                  className="gap-2 shrink-0"
                >
                  {copied ? (
                    <>
                      <Check className="w-4 h-4" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="w-4 h-4" />
                      Copy
                    </>
                  )}
                </Button>
              </div>
            </div>

            <DialogFooter>
              <Button onClick={handleClose}>Done</Button>
            </DialogFooter>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                Key Name
              </label>
              <Input
                placeholder="e.g., Production API Key"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                className="bg-background/50"
              />
              <p className="text-xs text-muted-foreground">
                A descriptive name to identify this key.
              </p>
            </div>

            <div className="space-y-2">
              <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                Permissions
              </label>
              <div className="space-y-2">
                {AVAILABLE_SCOPES.map((scope) => (
                  <div
                    key={scope.id}
                    className={cn(
                      "flex items-center justify-between p-3 rounded-lg border cursor-pointer transition-colors",
                      selectedScopes.includes(scope.id)
                        ? "border-primary/50 bg-primary/5"
                        : "border-border/40 bg-background/30 hover:border-border/60"
                    )}
                    onClick={() => toggleScope(scope.id)}
                  >
                    <div>
                      <h5 className="text-sm font-medium">{scope.label}</h5>
                      <p className="text-xs text-muted-foreground">
                        {scope.description}
                      </p>
                    </div>
                    <Switch
                      checked={selectedScopes.includes(scope.id)}
                      onCheckedChange={() => toggleScope(scope.id)}
                    />
                  </div>
                ))}
              </div>
            </div>

            <div className="space-y-2">
              <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                Expiration
              </label>
              <select
                value={expiresIn}
                onChange={(e) => setExpiresIn(e.target.value)}
                className="w-full h-10 px-3 rounded-md border border-border/50 bg-background/50 text-sm"
              >
                <option value="never">Never expires</option>
                <option value="30d">30 days</option>
                <option value="90d">90 days</option>
                <option value="1y">1 year</option>
              </select>
            </div>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={handleClose}>
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={isLoading || !name.trim() || selectedScopes.length === 0}
              >
                {isLoading ? (
                  <Loader2 className="w-4 h-4 animate-spin mr-2" />
                ) : (
                  <Key className="w-4 h-4 mr-2" />
                )}
                Create Key
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}
