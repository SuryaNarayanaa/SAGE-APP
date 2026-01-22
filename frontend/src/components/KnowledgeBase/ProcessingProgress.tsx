import { useQuery } from "convex/react"
import { api } from "../../../../convex/_generated/api"
import type { Id } from "../../../../convex/_generated/dataModel"
import { cn } from "@/lib/utils"
import { Loader2 } from "lucide-react"

/**
 * Processing Progress Component
 * 
 * Displays real-time progress for document processing.
 * Uses Convex reactive queries to update automatically.
 */

interface ProcessingProgressProps {
  documentId: Id<"documents">
  className?: string
  compact?: boolean
}

/**
 * Get human-readable status message based on progress percentage
 */
function getStatusMessage(progress: number): string {
  if (progress < 5) return "Starting..."
  if (progress < 15) return "Downloading..."
  if (progress < 30) return "Parsing document..."
  if (progress < 45) return "Chunking text..."
  if (progress < 60) return "Generating embeddings..."
  if (progress < 75) return "Extracting entities..."
  if (progress < 90) return "Building knowledge graph..."
  if (progress < 100) return "Finalizing..."
  return "Complete"
}

export function ProcessingProgress({ 
  documentId, 
  className,
  compact = false 
}: ProcessingProgressProps) {
  // Get processing status from Convex (real-time reactive query)
  const status = useQuery(api.jobs.getDocumentProcessingStatus, { documentId })

  // Don't render if no jobs or all completed
  if (!status || status.totalJobs === 0) {
    return null
  }

  // Don't render if processing is complete
  if (status.document?.status === "completed") {
    return null
  }

  const progress = status.overallProgress || 0
  const isProcessing = status.runningJobs > 0 || status.pendingJobs > 0
  const hasFailed = status.failedJobs > 0

  if (!isProcessing && !hasFailed) {
    return null
  }

  if (compact) {
    return (
      <div className={cn("flex items-center gap-2", className)}>
        {isProcessing && (
          <>
            <Loader2 className="w-3 h-3 animate-spin text-primary" />
            <div className="flex-1 h-1.5 bg-muted rounded-full overflow-hidden max-w-[60px]">
              <div 
                className="h-full bg-primary rounded-full transition-all duration-300"
                style={{ width: `${progress}%` }}
              />
            </div>
            <span className="text-[10px] text-muted-foreground font-mono">
              {progress}%
            </span>
          </>
        )}
        {hasFailed && (
          <span className="text-[10px] text-destructive font-mono">Failed</span>
        )}
      </div>
    )
  }

  return (
    <div className={cn("space-y-2", className)}>
      <div className="flex items-center justify-between text-xs">
        <div className="flex items-center gap-2">
          {isProcessing && (
            <Loader2 className="w-3.5 h-3.5 animate-spin text-primary" />
          )}
          <span className={cn(
            "font-medium",
            hasFailed ? "text-destructive" : "text-foreground"
          )}>
            {hasFailed ? "Processing failed" : getStatusMessage(progress)}
          </span>
        </div>
        <span className="text-muted-foreground font-mono">
          {progress}%
        </span>
      </div>
      
      <div className="h-2 bg-muted rounded-full overflow-hidden">
        <div 
          className={cn(
            "h-full rounded-full transition-all duration-500 ease-out",
            hasFailed ? "bg-destructive" : "bg-primary"
          )}
          style={{ width: `${progress}%` }}
        />
      </div>

      {/* Show individual job steps if available */}
      {status.jobs && status.jobs.length > 0 && (
        <div className="flex flex-wrap gap-1 mt-2">
          {status.jobs.map((job: any) => (
            <span 
              key={job._id}
              className={cn(
                "text-[9px] px-1.5 py-0.5 rounded font-mono uppercase tracking-wider",
                job.status === "completed" && "bg-emerald-500/10 text-emerald-600",
                job.status === "running" && "bg-primary/10 text-primary animate-pulse",
                job.status === "pending" && "bg-muted text-muted-foreground",
                job.status === "failed" && "bg-destructive/10 text-destructive"
              )}
            >
              {job.jobType}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

/**
 * Inline processing indicator for table rows
 */
export function ProcessingIndicator({ 
  documentId 
}: { 
  documentId: Id<"documents"> 
}) {
  const status = useQuery(api.jobs.getDocumentProcessingStatus, { documentId })

  if (!status || status.totalJobs === 0) {
    return null
  }

  const isProcessing = status.runningJobs > 0 || status.pendingJobs > 0
  
  if (!isProcessing) {
    return null
  }

  return (
    <div className="inline-flex items-center gap-1.5">
      <Loader2 className="w-3 h-3 animate-spin text-amber-500" />
      <span className="text-[10px] text-amber-500 font-mono">
        {status.overallProgress}%
      </span>
    </div>
  )
}
