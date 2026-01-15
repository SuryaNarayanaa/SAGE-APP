import { SearchX, ServerCrash } from "lucide-react"
import { cn } from "@/lib/utils"
import { Button } from "@/components/ui/button"

interface EmptyStateProps {
  title?: string
  description?: string
  icon?: React.ElementType
  action?: React.ReactNode
  className?: string
}

export function EmptyState({
  title = "No data found",
  description = "No results match your criteria.",
  icon: Icon = SearchX,
  action,
  className
}: EmptyStateProps) {
  return (
    <div className={cn(
      "flex flex-col items-center justify-center p-8 text-center animate-in fade-in-50 zoom-in-95",
      className
    )}>
      <div className="flex h-20 w-20 items-center justify-center rounded-full bg-muted/50 mb-4">
        <Icon className="h-10 w-10 text-muted-foreground" />
      </div>
      <h3 className="text-lg font-semibold text-foreground mb-2">{title}</h3>
      <p className="text-sm text-muted-foreground max-w-sm mb-6">{description}</p>
      {action}
    </div>
  )
}

interface ErrorStateProps {
  title?: string
  error?: Error | string
  retryAction?: () => void
  className?: string
}

export function ErrorState({
  title = "Something went wrong",
  error,
  retryAction,
  className
}: ErrorStateProps) {
  return (
    <div className={cn(
      "flex flex-col items-center justify-center p-8 text-center border border-destructive/20 rounded-lg bg-destructive/5",
      className
    )}>
      <ServerCrash className="h-12 w-12 text-destructive mb-4" />
      <h3 className="text-lg font-semibold text-foreground mb-2">{title}</h3>
      <p className="text-sm text-muted-foreground max-w-sm mb-6">
        {typeof error === 'string' ? error : error?.message || "An unexpected error occurred."}
      </p>
      {retryAction && (
        <Button variant="outline" onClick={retryAction} className="border-destructive/30 hover:bg-destructive/10">
          Try Again
        </Button>
      )}
    </div>
  )
}

export function TableSkeleton({ rows = 5, columns = 4 }: { rows?: number, columns?: number }) {
  return (
    <div className="w-full space-y-4 p-4">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex gap-4">
          {Array.from({ length: columns }).map((_, j) => (
            <div 
              key={j} 
              className="h-8 rounded bg-muted/50 animate-pulse" 
              style={{ width: `${Math.random() * 50 + 50}%`, opacity: 1 - (i * 0.15) }} 
            />
          ))}
        </div>
      ))}
    </div>
  )
}
