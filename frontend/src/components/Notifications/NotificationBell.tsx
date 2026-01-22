/**
 * Notification Bell Component
 * 
 * Bell icon with unread count badge that opens a dropdown with notifications.
 * Uses Convex reactive queries for real-time updates.
 * Enhanced with Framer Motion for buttery smooth animations.
 */

import { useState, useRef, useEffect } from "react"
import { useQuery, useMutation } from "convex/react"
import { AnimatePresence, motion } from "framer-motion"
import {
  Bell,
  CheckCheck,
  Trash2,
  FileText,
  AlertTriangle,
  Info,
  UserPlus,
  CreditCard,
  Loader2,
  X,
  Sparkles,
  Check,
  Clock,
  ChevronRight
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { useAuth } from "@/providers/AuthProvider"
import { api } from "../../../../convex/_generated/api"
import type { Id } from "../../../../convex/_generated/dataModel"

// ============================================================================
// TYPES
// ============================================================================

interface Notification {
  id: Id<"notifications">
  type: string
  title: string
  message: string
  link?: string
  isRead: boolean
  createdAt: number
  readAt?: number
}

interface NotificationBellProps {
  className?: string
}

// ============================================================================
// HELPERS
// ============================================================================

const NOTIFICATION_ICONS: Record<string, any> = {
  document_processed: FileText,
  document_failed: AlertTriangle,
  quota_warning: CreditCard,
  invitation_accepted: UserPlus,
  removed_from_workspace: AlertTriangle,
  ownership_transferred: Info,
  default: Bell,
}

// Enhanced color palette with gradients
const NOTIFICATION_STYLES: Record<string, { icon: string; bg: string; border: string; gradient: string }> = {
  document_processed: {
    icon: "text-emerald-500 dark:text-emerald-400",
    bg: "bg-emerald-500/10",
    border: "border-emerald-500/20",
    gradient: "from-emerald-500/5 to-transparent"
  },
  document_failed: {
    icon: "text-red-500 dark:text-red-400",
    bg: "bg-red-500/10",
    border: "border-red-500/20",
    gradient: "from-red-500/5 to-transparent"
  },
  quota_warning: {
    icon: "text-amber-500 dark:text-amber-400",
    bg: "bg-amber-500/10",
    border: "border-amber-500/20",
    gradient: "from-amber-500/5 to-transparent"
  },
  invitation_accepted: {
    icon: "text-blue-500 dark:text-blue-400",
    bg: "bg-blue-500/10",
    border: "border-blue-500/20",
    gradient: "from-blue-500/5 to-transparent"
  },
  removed_from_workspace: {
    icon: "text-red-500 dark:text-red-400",
    bg: "bg-red-500/10",
    border: "border-red-500/20",
    gradient: "from-red-500/5 to-transparent"
  },
  ownership_transferred: {
    icon: "text-violet-500 dark:text-violet-400",
    bg: "bg-violet-500/10",
    border: "border-violet-500/20",
    gradient: "from-violet-500/5 to-transparent"
  },
  default: {
    icon: "text-slate-500 dark:text-slate-400",
    bg: "bg-slate-500/10",
    border: "border-slate-500/20",
    gradient: "from-slate-500/5 to-transparent"
  },
}

function formatTimeAgo(timestamp: number): string {
  const now = Date.now()
  const diff = now - timestamp

  const seconds = Math.floor(diff / 1000)
  const minutes = Math.floor(seconds / 60)
  const hours = Math.floor(minutes / 60)
  const days = Math.floor(hours / 24)

  if (days > 0) return `${days}d ago`
  if (hours > 0) return `${hours}h ago`
  if (minutes > 0) return `${minutes}m ago`
  return "Just now"
}

// ============================================================================
// COMPONENT
// ============================================================================

export function NotificationBell({ className }: NotificationBellProps) {
  const { user } = useAuth()
  const [isOpen, setIsOpen] = useState(false)
  const dropdownRef = useRef<HTMLDivElement>(null)
  
  // Convex queries
  const notifications = useQuery(
    api.notifications?.getUserNotifications,
    user?.convexId ? { userId: user.convexId as Id<"users">, limit: 20 } : "skip"
  )
  const unreadCount = useQuery(
    api.notifications?.getUnreadCount,
    user?.convexId ? { userId: user.convexId as Id<"users"> } : "skip"
  )

  const markAsRead = useMutation(api.notifications?.markAsRead)
  const markAllAsRead = useMutation(api.notifications?.markAllAsRead)
  const deleteNotification = useMutation(api.notifications?.deleteNotification)
  const clearRead = useMutation(api.notifications?.clearReadNotifications)

  // Close dropdown on outside click
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false)
      }
    }

    document.addEventListener("mousedown", handleClickOutside)
    return () => document.removeEventListener("mousedown", handleClickOutside)
  }, [])

  // Close on escape key
  useEffect(() => {
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setIsOpen(false)
      }
    }
    if (isOpen) {
      document.addEventListener("keydown", handleEscape)
      return () => document.removeEventListener("keydown", handleEscape)
    }
  }, [isOpen])

  // Handlers
  const handleNotificationClick = async (notification: Notification) => {
    if (!notification.isRead) {
      await markAsRead({ notificationId: notification.id })
    }
    if (notification.link) {
      window.location.href = notification.link
    }
    setIsOpen(false)
  }

  const handleMarkAllRead = async () => {
    if (user?.convexId && markAllAsRead) {
      await markAllAsRead({ userId: user.convexId as Id<"users"> })
    }
  }

  const handleClearRead = async () => {
    if (user?.convexId && clearRead) {
      await clearRead({ userId: user.convexId as Id<"users"> })
    }
  }

  const handleDelete = async (e: React.MouseEvent, notification: Notification) => {
    e.stopPropagation()
    if (user?.convexId && deleteNotification) {
      await deleteNotification({ notificationId: notification.id, userId: user.convexId as Id<"users"> })
    }
  }

  const handleMarkSingleRead = async (e: React.MouseEvent, notification: Notification) => {
    e.stopPropagation()
    if (!notification.isRead && markAsRead) {
      await markAsRead({ notificationId: notification.id })
    }
  }

  if (!user) return null

  const hasUnread = unreadCount !== undefined && unreadCount > 0

  return (
    <div className={cn("relative z-50", className)} ref={dropdownRef}>
      {/* Bell Button */}
      <motion.div whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setIsOpen(!isOpen)}
          aria-label="Notifications"
          aria-expanded={isOpen}
          className={cn(
            "relative h-9 w-9 text-muted-foreground transition-colors duration-300",
            isOpen ? "bg-accent/50 text-foreground shadow-inner" : "hover:text-foreground hover:bg-accent/30"
          )}
        >
          <motion.div
            animate={hasUnread ? { rotate: [0, -10, 10, -10, 10, 0] } : {}}
            transition={{ 
              repeat: hasUnread ? Infinity : 0, 
              repeatDelay: 5, 
              duration: 1.5,
              ease: "easeInOut" 
            }}
          >
            <Bell className="h-[1.15rem] w-[1.15rem]" />
          </motion.div>
          
          {/* Unread Badge */}
          <AnimatePresence>
            {hasUnread && (
              <motion.span
                initial={{ scale: 0, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                exit={{ scale: 0, opacity: 0 }}
                className="absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center z-10"
              >
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-red-400 opacity-75" />
                <Badge
                  className="relative h-4 min-w-4 px-1 flex items-center justify-center bg-red-500 text-white text-[10px] font-bold rounded-full border border-background shadow-sm hover:bg-red-600 transition-colors"
                >
                  {unreadCount > 99 ? "99+" : unreadCount}
                </Badge>
              </motion.span>
            )}
          </AnimatePresence>
        </Button>
      </motion.div>

      {/* Dropdown */}
      <AnimatePresence>
        {isOpen && (
          <motion.div 
            initial={{ opacity: 0, y: 10, scale: 0.95, filter: "blur(10px)" }}
            animate={{ opacity: 1, y: 0, scale: 1, filter: "blur(0px)" }}
            exit={{ opacity: 0, y: 10, scale: 0.95, filter: "blur(10px)" }}
            transition={{ type: "spring", stiffness: 400, damping: 30 }}
            className={cn(
              "absolute right-0 mt-3 w-80 sm:w-96 rounded-2xl shadow-2xl overflow-hidden origin-top-right",
              "bg-background/80 backdrop-blur-xl border border-white/20 dark:border-white/10 ring-1 ring-black/5"
            )}
          >
            {/* Header */}
            <div className="flex items-center justify-between px-4 py-3 border-b border-border/40 bg-muted/40 backdrop-blur-md">
              <div className="flex items-center gap-2">
                <div className="p-1 rounded-md bg-primary/10">
                  <Sparkles className="h-3.5 w-3.5 text-primary" />
                </div>
                <h3 className="font-semibold text-sm tracking-tight">Notifications</h3>
                {hasUnread && (
                  <Badge variant="outline" className="h-5 px-1.5 text-[10px] font-medium bg-primary/5 text-primary border-primary/20">
                    {unreadCount} new
                  </Badge>
                )}
              </div>
              <div className="flex items-center gap-1">
                {hasUnread && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleMarkAllRead}
                    className="h-7 px-2 text-[10px] uppercase font-medium tracking-wide text-muted-foreground hover:text-primary hover:bg-primary/5 transition-colors"
                  >
                    Mark all read
                  </Button>
                )}
              </div>
            </div>

            {/* Notifications List */}
            <div className="max-h-[60vh] overflow-y-auto overflow-x-hidden custom-scrollbar bg-background/50">
              {notifications === undefined ? (
                <div className="flex flex-col items-center justify-center py-16 gap-3">
                  <motion.div 
                    animate={{ rotate: 360 }}
                    transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
                    className="relative"
                  >
                    <div className="absolute inset-0 bg-primary/30 rounded-full blur-lg" />
                    <Loader2 className="h-8 w-8 text-primary relative z-10" />
                  </motion.div>
                  <p className="text-xs font-medium text-muted-foreground">Syncing...</p>
                </div>
              ) : notifications.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-16 gap-4 text-muted-foreground/80">
                  <div className="relative group">
                    <motion.div 
                      initial={{ scale: 0.8, opacity: 0 }}
                      animate={{ scale: 1, opacity: 1 }}
                      transition={{ type: "spring", stiffness: 300, delay: 0.2 }}
                      className="absolute inset-0 bg-gradient-to-tr from-muted to-muted/50 rounded-full blur-xl opacity-50 group-hover:opacity-75 transition-opacity" 
                    />
                    <div className="relative p-5 rounded-full bg-gradient-to-b from-muted/50 to-muted/20 border border-border/50 shadow-sm">
                      <Bell className="h-8 w-8 text-muted-foreground/60" />
                    </div>
                  </div>
                  <div className="text-center space-y-1">
                    <p className="text-sm font-semibold text-foreground/80">All caught up!</p>
                    <p className="text-xs text-muted-foreground/70">No new notifications to show</p>
                  </div>
                </div>
              ) : (
                <div className="flex flex-col p-1">
                  <AnimatePresence initial={false} mode="popLayout">
                    {notifications.map((notification: Notification) => {
                      const Icon = NOTIFICATION_ICONS[notification.type] || NOTIFICATION_ICONS.default
                      const styles = NOTIFICATION_STYLES[notification.type] || NOTIFICATION_STYLES.default

                      return (
                        <motion.div
                          key={notification.id}
                          layout
                          initial={{ opacity: 0, x: 20, scale: 0.95 }}
                          animate={{ opacity: 1, x: 0, scale: 1 }}
                          exit={{ opacity: 0, x: -20, height: 0, marginBottom: 0, scale: 0.9 }}
                          transition={{ type: "spring", stiffness: 500, damping: 30 }}
                          className="mb-1 last:mb-0"
                        >
                          <div
                            onClick={() => handleNotificationClick(notification)}
                            className={cn(
                              "group relative flex items-start gap-3 p-3.5 rounded-xl cursor-pointer transition-all duration-200 border border-transparent",
                              "hover:bg-accent/60 hover:border-border/40 hover:shadow-sm",
                              !notification.isRead && "bg-gradient-to-r from-primary/[0.03] to-transparent border-primary/10"
                            )}
                          >
                            {/* Unread Indicator Bar */}
                            {!notification.isRead && (
                              <div className="absolute left-0 top-3 bottom-3 w-1 rounded-r-full bg-primary/60 shadow-[0_0_8px_rgba(var(--primary),0.5)]" />
                            )}

                            {/* Icon */}
                            <div className={cn(
                              "flex-shrink-0 p-2.5 rounded-xl border transition-all duration-300 shadow-sm group-hover:shadow-md",
                              styles.bg,
                              styles.border,
                              "group-hover:scale-105"
                            )}>
                              <Icon className={cn("h-4 w-4", styles.icon)} />
                            </div>
                            
                            {/* Content */}
                            <div className="flex-1 min-w-0 space-y-1">
                              <div className="flex items-start justify-between gap-2">
                                <h4 className={cn(
                                  "text-xs font-semibold leading-tight truncate transition-colors",
                                  !notification.isRead ? "text-foreground" : "text-foreground/70 group-hover:text-foreground"
                                )}>
                                  {notification.title}
                                </h4>
                                
                                {/* Actions - Hover only */}
                                <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity duration-200 -mr-1">
                                  {!notification.isRead && (
                                    <Button
                                      variant="ghost"
                                      size="icon"
                                      className="h-6 w-6 text-muted-foreground hover:text-primary hover:bg-primary/10"
                                      onClick={(e) => handleMarkSingleRead(e, notification)}
                                      title="Mark as read"
                                    >
                                      <Check className="h-3 w-3" />
                                    </Button>
                                  )}
                                  <Button
                                    variant="ghost"
                                    size="icon"
                                    className="h-6 w-6 text-muted-foreground hover:text-destructive hover:bg-destructive/10"
                                    onClick={(e) => handleDelete(e, notification)}
                                    title="Delete"
                                  >
                                    <X className="h-3 w-3" />
                                  </Button>
                                </div>
                              </div>
                              
                              <p className={cn(
                                "text-[11px] line-clamp-2 leading-relaxed transition-colors",
                                !notification.isRead ? "text-foreground/80" : "text-muted-foreground group-hover:text-muted-foreground/80"
                              )}>
                                {notification.message}
                              </p>
                              
                              <div className="flex items-center gap-2 pt-1">
                                <div className="flex items-center gap-1 text-[10px] text-muted-foreground/60 font-medium bg-muted/30 px-1.5 py-0.5 rounded-full border border-border/20">
                                  <Clock className="w-2.5 h-2.5" />
                                  {formatTimeAgo(notification.createdAt)}
                                </div>
                                
                                {notification.link && (
                                  <div className="flex items-center gap-0.5 text-[10px] text-primary/70 group-hover:text-primary transition-colors">
                                    <span>View details</span>
                                    <ChevronRight className="w-2.5 h-2.5" />
                                  </div>
                                )}
                              </div>
                            </div>
                          </div>
                        </motion.div>
                      )
                    })}
                  </AnimatePresence>
                </div>
              )}
            </div>

            {/* Footer */}
            {notifications && notifications.length > 0 && (
              <div className="p-2 border-t border-border/40 bg-muted/30 backdrop-blur-md">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleClearRead}
                  className="w-full h-8 text-xs text-muted-foreground hover:text-foreground hover:bg-background/80 transition-all gap-2 border border-transparent hover:border-border/30 hover:shadow-sm"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Clear read notifications
                </Button>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default NotificationBell
