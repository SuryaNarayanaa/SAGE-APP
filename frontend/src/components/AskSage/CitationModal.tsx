/**
 * Citation Modal Component
 * 
 * Displays full citation details with:
 * - Source snippet/quote
 * - Source metadata (page, timestamp, etc.)
 * - Navigation to source document
 * - Copy snippet functionality
 */

import * as React from "react"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import {
  FileText,
  Globe,
  Video,
  Headphones,
  Clock,
  BookOpen,
  Copy,
  Check,
  ExternalLink,
  ChevronRight,
} from "lucide-react"
import { cn } from "@/lib/utils"

export interface CitationData {
  name: string
  sourceType?: "pdf" | "web" | "video" | "audio" | "image" | "graph" | string
  snippet?: string
  page?: number
  timestampStart?: number
  timestampEnd?: number
  url?: string
  documentId?: string
  chunkId?: string
  relevanceScore?: number
}

interface CitationModalProps {
  citation: CitationData | null
  isOpen: boolean
  onClose: () => void
  onNavigateToDocument?: (documentId: string, page?: number) => void
}

function formatTimestamp(seconds: number): string {
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  return `${mins}:${secs.toString().padStart(2, "0")}`
}

function getSourceIcon(sourceType?: string) {
  switch (sourceType) {
    case "pdf":
      return <FileText className="w-4 h-4" />
    case "web":
      return <Globe className="w-4 h-4" />
    case "video":
    case "youtube":
      return <Video className="w-4 h-4" />
    case "audio":
      return <Headphones className="w-4 h-4" />
    default:
      return <BookOpen className="w-4 h-4" />
  }
}

function getSourceColor(sourceType?: string): string {
  switch (sourceType) {
    case "pdf":
      return "bg-red-500/10 text-red-500 border-red-500/20"
    case "web":
      return "bg-blue-500/10 text-blue-500 border-blue-500/20"
    case "video":
    case "youtube":
      return "bg-purple-500/10 text-purple-500 border-purple-500/20"
    case "audio":
      return "bg-amber-500/10 text-amber-500 border-amber-500/20"
    case "graph":
      return "bg-emerald-500/10 text-emerald-500 border-emerald-500/20"
    default:
      return "bg-muted text-muted-foreground border-border"
  }
}

export function CitationModal({
  citation,
  isOpen,
  onClose,
  onNavigateToDocument,
}: CitationModalProps) {
  const [copied, setCopied] = React.useState(false)

  if (!citation) return null

  const handleCopySnippet = async () => {
    if (citation.snippet) {
      await navigator.clipboard.writeText(citation.snippet)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    }
  }

  const handleOpenExternal = () => {
    if (citation.url) {
      window.open(citation.url, "_blank")
    }
  }

  const handleNavigateToSource = () => {
    if (citation.documentId && onNavigateToDocument) {
      onNavigateToDocument(citation.documentId, citation.page)
      onClose()
    }
  }

  const hasTimestamp = citation.timestampStart !== undefined
  const hasPage = citation.page !== undefined
  const hasDocument = !!citation.documentId
  const hasUrl = !!citation.url

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <div className="flex items-center gap-3">
            <div
              className={cn(
                "w-10 h-10 rounded-lg flex items-center justify-center border",
                getSourceColor(citation.sourceType)
              )}
            >
              {getSourceIcon(citation.sourceType)}
            </div>
            <div className="flex-1 min-w-0">
              <DialogTitle className="text-base truncate">
                {citation.name}
              </DialogTitle>
              <DialogDescription className="flex items-center gap-2 mt-0.5">
                <Badge
                  variant="outline"
                  className={cn("text-[10px] uppercase", getSourceColor(citation.sourceType))}
                >
                  {citation.sourceType || "document"}
                </Badge>
                {hasPage && (
                  <span className="text-xs text-muted-foreground">
                    Page {citation.page}
                  </span>
                )}
                {hasTimestamp && (
                  <span className="text-xs text-muted-foreground flex items-center gap-1">
                    <Clock className="w-3 h-3" />
                    {formatTimestamp(citation.timestampStart!)}
                    {citation.timestampEnd && ` - ${formatTimestamp(citation.timestampEnd)}`}
                  </span>
                )}
                {citation.relevanceScore !== undefined && (
                  <span className="text-xs text-muted-foreground">
                    {Math.round(citation.relevanceScore * 100)}% match
                  </span>
                )}
              </DialogDescription>
            </div>
          </div>
        </DialogHeader>

        {/* Snippet Content */}
        {citation.snippet && (
          <div className="relative mt-2">
            <div className="absolute left-0 top-0 bottom-0 w-1 bg-primary/30 rounded-full" />
            <blockquote className="pl-4 py-2 text-sm text-muted-foreground italic leading-relaxed max-h-[200px] overflow-y-auto">
              "{citation.snippet}"
            </blockquote>
            <Button
              variant="ghost"
              size="sm"
              className="absolute top-1 right-1 h-7 w-7 p-0"
              onClick={handleCopySnippet}
            >
              {copied ? (
                <Check className="w-3.5 h-3.5 text-emerald-500" />
              ) : (
                <Copy className="w-3.5 h-3.5 text-muted-foreground" />
              )}
            </Button>
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center gap-2 mt-4 pt-4 border-t">
          {hasDocument && onNavigateToDocument && (
            <Button
              variant="default"
              size="sm"
              className="flex-1"
              onClick={handleNavigateToSource}
            >
              <FileText className="w-4 h-4 mr-2" />
              View Source
              {hasPage && <span className="ml-1 opacity-70">p.{citation.page}</span>}
              <ChevronRight className="w-4 h-4 ml-auto" />
            </Button>
          )}
          {hasUrl && (
            <Button
              variant={hasDocument ? "outline" : "default"}
              size="sm"
              className={hasDocument ? "" : "flex-1"}
              onClick={handleOpenExternal}
            >
              <ExternalLink className="w-4 h-4 mr-2" />
              Open Link
            </Button>
          )}
          {!hasDocument && !hasUrl && (
            <p className="text-xs text-muted-foreground">
              This citation is from your knowledge graph
            </p>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}
