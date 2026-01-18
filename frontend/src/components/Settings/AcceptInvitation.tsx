/**
 * Accept Invitation Page
 * 
 * Displayed when a user clicks an invitation link.
 * Allows them to accept or decline the workspace invitation.
 */

import * as React from "react"
import { useSearchParams, useNavigate } from "react-router-dom"
import {
  Users,
  Check,
  X,
  Loader2,
  AlertCircle,
  Building,
  Mail,
  Clock,
} from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription, CardFooter } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { useAuth } from "@/providers/AuthProvider"
import { useMutation, useQuery } from "convex/react"
import { api } from "../../../../convex/_generated/api"
import type { Id } from "../../../../convex/_generated/dataModel"

export function AcceptInvitation() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const { user, isAuthenticated } = useAuth()
  const token = searchParams.get("token")

  // Query invitation details
  const invitation = useQuery(
    api.invitations.getInvitationByToken,
    token ? { token } : "skip"
  )

  // Mutations
  const acceptInvitation = useMutation(api.invitations.acceptInvitation)
  const declineInvitation = useMutation(api.invitations.declineInvitation)

  // State
  const [isAccepting, setIsAccepting] = React.useState(false)
  const [isDeclining, setIsDeclining] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)
  const [success, setSuccess] = React.useState<{ workspaceName: string } | null>(null)

  const convexId = user?.convexId as Id<"users"> | undefined

  const handleAccept = async () => {
    if (!token || !convexId) return

    setIsAccepting(true)
    setError(null)

    try {
      const result = await acceptInvitation({
        token,
        userId: convexId,
      })
      setSuccess({ workspaceName: result.workspaceName })
      
      // Redirect to dashboard after 2 seconds
      setTimeout(() => {
        navigate("/dashboard")
      }, 2000)
    } catch (err: any) {
      setError(err.message || "Failed to accept invitation")
    } finally {
      setIsAccepting(false)
    }
  }

  const handleDecline = async () => {
    if (!token) return

    setIsDeclining(true)
    setError(null)

    try {
      await declineInvitation({ token })
      navigate("/")
    } catch (err: any) {
      setError(err.message || "Failed to decline invitation")
    } finally {
      setIsDeclining(false)
    }
  }

  // No token provided
  if (!token) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background p-4">
        <Card className="w-full max-w-md">
          <CardContent className="flex flex-col items-center py-12">
            <AlertCircle className="w-16 h-16 text-destructive mb-4" />
            <h2 className="text-xl font-bold mb-2">Invalid Invitation Link</h2>
            <p className="text-muted-foreground text-center">
              This invitation link is invalid or malformed.
            </p>
            <Button onClick={() => navigate("/")} className="mt-6">
              Go to Home
            </Button>
          </CardContent>
        </Card>
      </div>
    )
  }

  // Loading invitation
  if (invitation === undefined) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background p-4">
        <Card className="w-full max-w-md">
          <CardContent className="flex flex-col items-center py-12">
            <Loader2 className="w-12 h-12 animate-spin text-primary mb-4" />
            <p className="text-muted-foreground">Loading invitation...</p>
          </CardContent>
        </Card>
      </div>
    )
  }

  // Invitation not found
  if (invitation === null) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background p-4">
        <Card className="w-full max-w-md">
          <CardContent className="flex flex-col items-center py-12">
            <AlertCircle className="w-16 h-16 text-destructive mb-4" />
            <h2 className="text-xl font-bold mb-2">Invitation Not Found</h2>
            <p className="text-muted-foreground text-center">
              This invitation may have been revoked or doesn't exist.
            </p>
            <Button onClick={() => navigate("/")} className="mt-6">
              Go to Home
            </Button>
          </CardContent>
        </Card>
      </div>
    )
  }

  // Invitation already used or expired
  if (invitation.status !== "pending" || invitation.isExpired) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background p-4">
        <Card className="w-full max-w-md">
          <CardContent className="flex flex-col items-center py-12">
            <AlertCircle
              className={cn(
                "w-16 h-16 mb-4",
                invitation.status === "accepted"
                  ? "text-emerald-500"
                  : "text-muted-foreground"
              )}
            />
            <h2 className="text-xl font-bold mb-2">
              {invitation.status === "accepted"
                ? "Invitation Already Accepted"
                : invitation.status === "declined"
                ? "Invitation Declined"
                : "Invitation Expired"}
            </h2>
            <p className="text-muted-foreground text-center">
              {invitation.status === "accepted"
                ? "You've already joined this workspace."
                : invitation.status === "declined"
                ? "This invitation was declined."
                : "This invitation has expired. Ask the workspace owner for a new invitation."}
            </p>
            <Button onClick={() => navigate("/dashboard")} className="mt-6">
              Go to Dashboard
            </Button>
          </CardContent>
        </Card>
      </div>
    )
  }

  // Success state
  if (success) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background p-4">
        <Card className="w-full max-w-md">
          <CardContent className="flex flex-col items-center py-12">
            <div className="w-16 h-16 rounded-full bg-emerald-500/10 flex items-center justify-center mb-4">
              <Check className="w-8 h-8 text-emerald-500" />
            </div>
            <h2 className="text-xl font-bold mb-2">Welcome to {success.workspaceName}!</h2>
            <p className="text-muted-foreground text-center">
              You've successfully joined the workspace. Redirecting to dashboard...
            </p>
            <Loader2 className="w-6 h-6 animate-spin text-primary mt-4" />
          </CardContent>
        </Card>
      </div>
    )
  }

  // Not authenticated - show sign in prompt
  if (!isAuthenticated || !convexId) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background p-4">
        <Card className="w-full max-w-md">
          <CardHeader className="text-center">
            <div className="w-16 h-16 rounded-full bg-primary/10 flex items-center justify-center mx-auto mb-4">
              <Users className="w-8 h-8 text-primary" />
            </div>
            <CardTitle>You're Invited!</CardTitle>
            <CardDescription>
              Sign in to accept your invitation to {invitation.workspace?.name}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="p-4 rounded-lg bg-sidebar-accent/30 space-y-3">
              <div className="flex items-center gap-3">
                <Building className="w-5 h-5 text-muted-foreground" />
                <div>
                  <p className="text-sm font-medium">{invitation.workspace?.name}</p>
                  <p className="text-xs text-muted-foreground">Workspace</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <Mail className="w-5 h-5 text-muted-foreground" />
                <div>
                  <p className="text-sm font-medium">{invitation.inviter?.name}</p>
                  <p className="text-xs text-muted-foreground">Invited by</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <Badge variant="secondary">{invitation.role}</Badge>
              </div>
            </div>
          </CardContent>
          <CardFooter>
            <Button onClick={() => navigate("/auth")} className="w-full">
              Sign In to Accept
            </Button>
          </CardFooter>
        </Card>
      </div>
    )
  }

  // Main invitation view
  return (
    <div className="min-h-screen flex items-center justify-center bg-background p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <div className="w-16 h-16 rounded-full bg-primary/10 flex items-center justify-center mx-auto mb-4">
            <Users className="w-8 h-8 text-primary" />
          </div>
          <CardTitle>You're Invited!</CardTitle>
          <CardDescription>
            {invitation.inviter?.name} has invited you to join their workspace
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-4">
          {error && (
            <div className="flex items-center gap-2 p-3 rounded-lg bg-destructive/10 text-destructive text-sm">
              <AlertCircle className="w-4 h-4" />
              {error}
            </div>
          )}

          <div className="p-4 rounded-lg bg-sidebar-accent/30 space-y-3">
            <div className="flex items-center gap-3">
              <Building className="w-5 h-5 text-muted-foreground" />
              <div>
                <p className="text-sm font-medium">{invitation.workspace?.name}</p>
                <p className="text-xs text-muted-foreground">Workspace</p>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <Mail className="w-5 h-5 text-muted-foreground" />
              <div>
                <p className="text-sm font-medium">{invitation.inviter?.name}</p>
                <p className="text-xs text-muted-foreground">{invitation.inviter?.email}</p>
              </div>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Your role:</span>
              <Badge variant="secondary" className="capitalize">
                {invitation.role}
              </Badge>
            </div>

            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Clock className="w-3 h-3" />
              Expires{" "}
              {new Date(invitation.expiresAt).toLocaleDateString("en-US", {
                month: "short",
                day: "numeric",
                year: "numeric",
              })}
            </div>
          </div>

          <div className="p-4 rounded-lg bg-primary/5 border border-primary/20">
            <p className="text-sm text-center">
              You're signed in as <strong>{user?.email}</strong>
            </p>
          </div>
        </CardContent>

        <CardFooter className="flex gap-3">
          <Button
            variant="outline"
            onClick={handleDecline}
            disabled={isDeclining || isAccepting}
            className="flex-1"
          >
            {isDeclining ? (
              <Loader2 className="w-4 h-4 animate-spin mr-2" />
            ) : (
              <X className="w-4 h-4 mr-2" />
            )}
            Decline
          </Button>
          <Button
            onClick={handleAccept}
            disabled={isAccepting || isDeclining}
            className="flex-1"
          >
            {isAccepting ? (
              <Loader2 className="w-4 h-4 animate-spin mr-2" />
            ) : (
              <Check className="w-4 h-4 mr-2" />
            )}
            Accept & Join
          </Button>
        </CardFooter>
      </Card>
    </div>
  )
}
