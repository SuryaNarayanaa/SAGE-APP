/**
 * Team Management Settings Component
 * 
 * Allows workspace owners and admins to manage team members,
 * send invitations, and control access.
 */

import * as React from "react"
import {
  Users,
  UserPlus,
  Mail,
  Crown,
  Shield,
  User,
  MoreHorizontal,
  Trash2,
  RefreshCw,
  Check,
  X,
  Loader2,
  Clock,
  AlertCircle,
} from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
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

interface TeamSettingsProps {
  workspaceId?: Id<"workspaces">
}

export function TeamSettings({ workspaceId }: TeamSettingsProps) {
  const { user } = useAuth()
  const convexId = user?.convexId as Id<"users"> | undefined

  // Queries
  const members = useQuery(
    api.workspaces.getMembers,
    workspaceId ? { workspaceId } : "skip"
  )
  const invitations = useQuery(
    api.invitations.listWorkspaceInvitations,
    workspaceId ? { workspaceId } : "skip"
  )
  const workspace = useQuery(
    api.workspaces.getCurrent,
    convexId ? { userId: convexId } : "skip"
  )

  // State
  const [showInviteModal, setShowInviteModal] = React.useState(false)
  const [message, setMessage] = React.useState<{ type: "success" | "error"; text: string } | null>(null)

  const isOwner = workspace?.ownerId === convexId
  const isAdmin = user?.role === "admin"
  const canManage = isOwner || isAdmin

  if (!workspaceId) {
    return (
      <Card className="border-none bg-sidebar-accent/30 shadow-none">
        <CardContent className="flex items-center justify-center py-12">
          <p className="text-muted-foreground">No workspace selected</p>
        </CardContent>
      </Card>
    )
  }

  return (
    <div className="space-y-6">
      {/* Team Members Section */}
      <Card className="border-none bg-sidebar-accent/30 shadow-none">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Users className="w-5 h-5 text-primary" />
                Team Members
              </CardTitle>
              <CardDescription>
                Manage your workspace team members and their roles.
              </CardDescription>
            </div>
            {canManage && (
              <Button onClick={() => setShowInviteModal(true)} className="gap-2">
                <UserPlus className="w-4 h-4" />
                Invite Member
              </Button>
            )}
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

          {/* Members List */}
          <div className="space-y-2">
            {members?.map((member) => (
              <MemberRow
                key={member.id}
                member={{
                  ...member,
                  name: member.name ?? member.email ?? "Unknown user",
                  email: member.email ?? "No email",
                  role: member.role ?? "user",
                }}
                workspaceId={workspaceId}
                currentUserId={convexId}
                isOwner={isOwner}
                canManage={canManage}
                onMessage={setMessage}
              />
            ))}
          </div>

          {members?.length === 0 && (
            <div className="flex flex-col items-center justify-center py-8 text-muted-foreground">
              <Users className="w-12 h-12 mb-4 opacity-50" />
              <p>No team members yet</p>
              <p className="text-sm">Invite someone to collaborate</p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Pending Invitations Section */}
      <Card className="border-none bg-sidebar-accent/30 shadow-none">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Mail className="w-5 h-5 text-primary" />
            Pending Invitations
          </CardTitle>
          <CardDescription>
            Invitations that have been sent but not yet accepted.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-2">
            {invitations
              ?.filter((inv) => inv.status === "pending")
              .map((invitation) => (
                <InvitationRow
                  key={invitation.id}
                  invitation={{
                    ...invitation,
                    inviter: invitation.inviter
                      ? {
                          name: invitation.inviter.name ?? invitation.inviter.email ?? "Unknown",
                          email: invitation.inviter.email ?? "No email",
                        }
                      : null,
                  }}
                  workspaceId={workspaceId}
                  currentUserId={convexId}
                  canManage={canManage}
                  onMessage={setMessage}
                />
              ))}
          </div>

          {invitations?.filter((inv) => inv.status === "pending").length === 0 && (
            <div className="flex flex-col items-center justify-center py-8 text-muted-foreground">
              <Mail className="w-12 h-12 mb-4 opacity-50" />
              <p>No pending invitations</p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Invite Modal */}
      <InviteModal
        open={showInviteModal}
        onOpenChange={setShowInviteModal}
        workspaceId={workspaceId}
        inviterUserId={convexId}
        onMessage={setMessage}
      />
    </div>
  )
}

// ============================================================================
// MEMBER ROW COMPONENT
// ============================================================================

interface MemberRowProps {
  member: {
    id: Id<"users">
    name: string
    email: string
    role: string
    avatarUrl?: string
    isOwner: boolean
  }
  workspaceId: Id<"workspaces">
  currentUserId?: Id<"users">
  isOwner: boolean
  canManage: boolean
  onMessage: (msg: { type: "success" | "error"; text: string } | null) => void
}

function MemberRow({
  member,
  workspaceId,
  currentUserId,
  isOwner,
  canManage,
  onMessage,
}: MemberRowProps) {
  const [isLoading, setIsLoading] = React.useState(false)
  
  const updateRole = useMutation(api.workspaces.updateMemberRole)
  const removeMember = useMutation(api.workspaces.removeMember)

  const handleRoleChange = async (newRole: "user" | "admin") => {
    if (!currentUserId) return
    setIsLoading(true)
    try {
      await updateRole({
        workspaceId,
        requestingUserId: currentUserId,
        targetUserId: member.id,
        newRole,
      })
      onMessage({ type: "success", text: `Role updated to ${newRole}` })
    } catch (error: any) {
      onMessage({ type: "error", text: error.message || "Failed to update role" })
    } finally {
      setIsLoading(false)
    }
  }

  const handleRemove = async () => {
    if (!currentUserId) return
    if (!confirm(`Remove ${member.name} from the workspace?`)) return
    
    setIsLoading(true)
    try {
      await removeMember({
        workspaceId,
        requestingUserId: currentUserId,
        targetUserId: member.id,
      })
      onMessage({ type: "success", text: `${member.name} has been removed` })
    } catch (error: any) {
      onMessage({ type: "error", text: error.message || "Failed to remove member" })
    } finally {
      setIsLoading(false)
    }
  }

  const getRoleIcon = () => {
    if (member.isOwner) return <Crown className="w-4 h-4 text-yellow-500" />
    if (member.role === "admin") return <Shield className="w-4 h-4 text-blue-500" />
    return <User className="w-4 h-4 text-muted-foreground" />
  }

  const getRoleBadge = () => {
    if (member.isOwner) return "Owner"
    if (member.role === "admin") return "Admin"
    return "Member"
  }

  const isSelf = member.id === currentUserId

  return (
    <div className="flex items-center justify-between p-4 rounded-xl border border-border/40 bg-background/30 group hover:border-primary/30 transition-colors">
      <div className="flex items-center gap-4">
        <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center">
          <span className="text-sm font-bold text-primary">
            {member.name?.substring(0, 2).toUpperCase() || "U"}
          </span>
        </div>
        <div>
          <div className="flex items-center gap-2">
            <h5 className="font-bold text-sm">{member.name}</h5>
            {isSelf && (
              <Badge variant="outline" className="text-[10px]">
                You
              </Badge>
            )}
          </div>
          <p className="text-xs text-muted-foreground">{member.email}</p>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <Badge
          variant="secondary"
          className={cn(
            "text-[10px] border-none flex items-center gap-1",
            member.isOwner && "bg-yellow-500/10 text-yellow-600",
            member.role === "admin" && !member.isOwner && "bg-blue-500/10 text-blue-500"
          )}
        >
          {getRoleIcon()}
          {getRoleBadge()}
        </Badge>

        {canManage && !member.isOwner && !isSelf && (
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
              {isOwner && (
                <>
                  <DropdownMenuItem onClick={() => handleRoleChange("admin")}>
                    <Shield className="w-4 h-4 mr-2" />
                    Make Admin
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => handleRoleChange("user")}>
                    <User className="w-4 h-4 mr-2" />
                    Make Member
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                </>
              )}
              <DropdownMenuItem
                onClick={handleRemove}
                className="text-destructive focus:text-destructive"
              >
                <Trash2 className="w-4 h-4 mr-2" />
                Remove from Workspace
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        )}
      </div>
    </div>
  )
}

// ============================================================================
// INVITATION ROW COMPONENT
// ============================================================================

interface InvitationRowProps {
  invitation: {
    id: Id<"invitations">
    email: string
    role: string
    status: string
    expiresAt: number
    isExpired: boolean
    createdAt: number
    inviter: { name: string; email: string } | null
  }
  workspaceId: Id<"workspaces">
  currentUserId?: Id<"users">
  canManage: boolean
  onMessage: (msg: { type: "success" | "error"; text: string } | null) => void
}

function InvitationRow({
  invitation,
  currentUserId,
  canManage,
  onMessage,
}: InvitationRowProps) {
  const [isLoading, setIsLoading] = React.useState(false)

  const revokeInvitation = useMutation(api.invitations.revokeInvitation)
  const resendInvitation = useMutation(api.invitations.resendInvitation)

  const handleRevoke = async () => {
    if (!currentUserId) return
    if (!confirm(`Revoke invitation for ${invitation.email}?`)) return

    setIsLoading(true)
    try {
      await revokeInvitation({
        invitationId: invitation.id,
        userId: currentUserId,
      })
      onMessage({ type: "success", text: "Invitation revoked" })
    } catch (error: any) {
      onMessage({ type: "error", text: error.message || "Failed to revoke" })
    } finally {
      setIsLoading(false)
    }
  }

  const handleResend = async () => {
    if (!currentUserId) return

    setIsLoading(true)
    try {
      await resendInvitation({
        invitationId: invitation.id,
        userId: currentUserId,
      })
      onMessage({ type: "success", text: "Invitation resent" })
    } catch (error: any) {
      onMessage({ type: "error", text: error.message || "Failed to resend" })
    } finally {
      setIsLoading(false)
    }
  }

  const daysUntilExpiry = Math.ceil(
    (invitation.expiresAt - Date.now()) / (1000 * 60 * 60 * 24)
  )

  return (
    <div className="flex items-center justify-between p-4 rounded-xl border border-border/40 bg-background/30 group hover:border-primary/30 transition-colors">
      <div className="flex items-center gap-4">
        <div className="w-10 h-10 rounded-full bg-muted/50 flex items-center justify-center">
          <Mail className="w-5 h-5 text-muted-foreground" />
        </div>
        <div>
          <h5 className="font-bold text-sm">{invitation.email}</h5>
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span>Invited by {invitation.inviter?.name || "Unknown"}</span>
            <span>-</span>
            <span className="flex items-center gap-1">
              <Clock className="w-3 h-3" />
              {invitation.isExpired
                ? "Expired"
                : `Expires in ${daysUntilExpiry} days`}
            </span>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <Badge variant="secondary" className="text-[10px] border-none">
          {invitation.role}
        </Badge>

        {canManage && (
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
              <DropdownMenuItem onClick={handleResend}>
                <RefreshCw className="w-4 h-4 mr-2" />
                Resend Invitation
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem
                onClick={handleRevoke}
                className="text-destructive focus:text-destructive"
              >
                <X className="w-4 h-4 mr-2" />
                Revoke Invitation
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        )}
      </div>
    </div>
  )
}

// ============================================================================
// INVITE MODAL COMPONENT
// ============================================================================

interface InviteModalProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  workspaceId: Id<"workspaces">
  inviterUserId?: Id<"users">
  onMessage: (msg: { type: "success" | "error"; text: string } | null) => void
}

function InviteModal({
  open,
  onOpenChange,
  workspaceId,
  inviterUserId,
  onMessage,
}: InviteModalProps) {
  const [email, setEmail] = React.useState("")
  const [role, setRole] = React.useState<"viewer" | "member" | "admin">("member")
  const [isLoading, setIsLoading] = React.useState(false)
  const [inviteUrl, setInviteUrl] = React.useState<string | null>(null)

  const sendInvitation = useMutation(api.invitations.sendInvitation)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!inviterUserId || !email.trim()) return

    setIsLoading(true)
    setInviteUrl(null)

    try {
      const result = await sendInvitation({
        workspaceId,
        inviterUserId,
        email: email.trim(),
        role,
      })
      
      setInviteUrl(result.inviteUrl)
      onMessage({ type: "success", text: `Invitation sent to ${email}` })
      setEmail("")
    } catch (error: any) {
      onMessage({ type: "error", text: error.message || "Failed to send invitation" })
    } finally {
      setIsLoading(false)
    }
  }

  const handleCopyLink = () => {
    if (inviteUrl) {
      navigator.clipboard.writeText(window.location.origin + inviteUrl)
      onMessage({ type: "success", text: "Invite link copied to clipboard" })
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <UserPlus className="w-5 h-5 text-primary" />
            Invite Team Member
          </DialogTitle>
          <DialogDescription>
            Send an invitation to add someone to your workspace.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
              Email Address
            </label>
            <Input
              type="email"
              placeholder="colleague@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="bg-background/50"
            />
          </div>

          <div className="space-y-2">
            <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
              Role
            </label>
            <Select value={role} onValueChange={(v: any) => setRole(v)}>
              <SelectTrigger className="bg-background/50">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="viewer">
                  <div className="flex items-center gap-2">
                    <User className="w-4 h-4" />
                    <div>
                      <span className="font-medium">Viewer</span>
                      <span className="text-xs text-muted-foreground ml-2">
                        Can view documents and queries
                      </span>
                    </div>
                  </div>
                </SelectItem>
                <SelectItem value="member">
                  <div className="flex items-center gap-2">
                    <User className="w-4 h-4" />
                    <div>
                      <span className="font-medium">Member</span>
                      <span className="text-xs text-muted-foreground ml-2">
                        Can upload and query
                      </span>
                    </div>
                  </div>
                </SelectItem>
                <SelectItem value="admin">
                  <div className="flex items-center gap-2">
                    <Shield className="w-4 h-4" />
                    <div>
                      <span className="font-medium">Admin</span>
                      <span className="text-xs text-muted-foreground ml-2">
                        Can manage members and settings
                      </span>
                    </div>
                  </div>
                </SelectItem>
              </SelectContent>
            </Select>
          </div>

          {inviteUrl && (
            <div className="p-4 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
              <p className="text-sm font-medium text-emerald-600 mb-2">
                Invitation sent successfully!
              </p>
              <div className="flex gap-2">
                <Input
                  value={window.location.origin + inviteUrl}
                  readOnly
                  className="text-xs font-mono"
                />
                <Button type="button" variant="outline" size="sm" onClick={handleCopyLink}>
                  Copy
                </Button>
              </div>
              <p className="text-xs text-muted-foreground mt-2">
                Share this link with the invitee or they can use the email they receive.
              </p>
            </div>
          )}

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={isLoading || !email.trim()}>
              {isLoading ? (
                <Loader2 className="w-4 h-4 animate-spin mr-2" />
              ) : (
                <Mail className="w-4 h-4 mr-2" />
              )}
              Send Invitation
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
