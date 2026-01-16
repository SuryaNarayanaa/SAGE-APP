import * as React from "react"
import { 
  Send, 
  Paperclip, 
  Globe, 
  Loader2,
  AlertCircle,
  FileText,
  RotateCcw,
  Sparkles,
  Clock
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "@/lib/utils"
import { useAuth } from "@/providers/AuthProvider"
import { useSageAgent, useRateLimits } from "@/hooks/useConvexAgent"

/**
 * ASK SAGE COMPONENT - Connected to AI Service with Agent Support
 * 
 * Features:
 * - Thread-based conversations with persistence
 * - Fallback to direct API when Convex isn't configured
 * - Rate limit awareness and feedback
 * - Tool call visualization
 */

interface Source {
  name: string
  page?: number
  snippet?: string
  url?: string
}

interface Message {
  id: string
  role: "user" | "assistant"
  content: string
  sources?: Source[]
  error?: boolean
  toolCalls?: Array<{ name: string; args: unknown }>
  createdAt?: number
}

interface AskSageProps {
  documentIds?: string[]
}

// Welcome message for new conversations
const WELCOME_MESSAGE: Message = {
  id: "welcome",
  role: "assistant",
  content: "Hello! I am SAGE. I can help you analyze your documents and answer complex questions using your knowledge graph.\n\nHow can I assist you today?",
  createdAt: Date.now(),
}

// Suggested queries for new users
const SUGGESTED_QUERIES = [
  "What are the key topics in my documents?",
  "Summarize the main findings across all sources",
  "Find connections between entities in my knowledge base",
  "What are the most frequently mentioned concepts?"
]

export function AskSage({ documentIds: _documentIds }: AskSageProps) {
  const [input, setInput] = React.useState("")
  const [useWebSearch, setUseWebSearch] = React.useState(true)
  const messagesEndRef = React.useRef<HTMLDivElement>(null)
  
  const { userId, isAuthenticated } = useAuth()
  
  // Use the SAGE agent hook for conversation management
  const {
    messages: agentMessages,
    isLoading,
    error: agentError,
    sendMessage,
    clearConversation,
  } = useSageAgent({
    userId: userId || "anonymous",
    onError: (error) => console.error("Agent error:", error),
  })

  // Check rate limits
  const { rateLimitStatus } = useRateLimits(userId)

  // Convert agent messages to display format with welcome message
  const displayMessages = React.useMemo<Message[]>(() => {
    if (agentMessages.length === 0) {
      return [WELCOME_MESSAGE]
    }
    return [
      WELCOME_MESSAGE,
      ...agentMessages.map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        toolCalls: m.toolCalls,
        createdAt: m.createdAt,
      })),
    ]
  }, [agentMessages])

  // Auto scroll to bottom on new messages
  React.useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [displayMessages])

  // Handle sending a message
  const handleSend = async () => {
    if (!input.trim() || isLoading) return
    
    const question = input.trim()
    setInput("")

    // Check authentication
    if (!isAuthenticated || !userId) {
      // This error will be shown through the agent hook
      return
    }

    // Check rate limits
    if (!rateLimitStatus.aiQueries.allowed) {
      return
    }

    try {
      await sendMessage(question)
    } catch (error) {
      // Error is handled by the hook
      console.error("Failed to send message:", error)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleSuggestedQuery = (query: string) => {
    setInput(query)
  }

  const handleNewConversation = () => {
    clearConversation()
  }

  // Format rate limit retry time
  const formatRetryTime = (retryAt?: number) => {
    if (!retryAt) return null
    const seconds = Math.ceil((retryAt - Date.now()) / 1000)
    if (seconds <= 0) return null
    return `${seconds}s`
  }

  const retryTime = formatRetryTime(rateLimitStatus.aiQueries.retryAt)
  const isRateLimited = !rateLimitStatus.aiQueries.allowed

  return (
    <div className="flex flex-col h-[calc(100vh-140px)] max-w-4xl mx-auto w-full relative">
      {/* Header with New Conversation button */}
      {agentMessages.length > 0 && (
        <div className="flex justify-end px-4 py-2 border-b border-border/20">
          <Button
            variant="ghost"
            size="sm"
            onClick={handleNewConversation}
            className="text-xs gap-1.5 text-muted-foreground hover:text-foreground"
          >
            <RotateCcw className="w-3 h-3" />
            New Conversation
          </Button>
        </div>
      )}

      {/* Chat Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-8 scrollbar-hide">
        {displayMessages.map((msg) => (
          <div key={msg.id} className={cn(
            "flex flex-col max-w-[85%] animate-in fade-in slide-in-from-bottom-2 duration-300",
            msg.role === "user" ? "ml-auto items-end" : "items-start"
          )}>
            <div className={cn(
              "px-5 py-4 rounded-2xl text-sm leading-relaxed shadow-sm border",
              msg.role === "user" 
                ? "bg-primary/10 border-primary/20 text-primary-foreground rounded-br-none" 
                : msg.error
                  ? "bg-destructive/10 border-destructive/20 text-foreground rounded-bl-none"
                  : "bg-card border-border/50 text-foreground rounded-bl-none backdrop-blur-md"
            )}>
              {msg.error && (
                <div className="flex items-center gap-2 mb-2 text-destructive">
                  <AlertCircle className="w-4 h-4" />
                  <span className="text-xs font-medium">Error</span>
                </div>
              )}
              
              {/* Tool calls indicator */}
              {msg.toolCalls && msg.toolCalls.length > 0 && (
                <div className="flex items-center gap-2 mb-3 pb-2 border-b border-border/30">
                  <Sparkles className="w-3.5 h-3.5 text-primary" />
                  <span className="text-xs text-muted-foreground">
                    Used: {msg.toolCalls.map(tc => tc.name).join(", ")}
                  </span>
                </div>
              )}
              
              {msg.content.split('\n').map((line: string, j: number) => (
                <p key={j} className={j > 0 ? "mt-3" : ""}>{line}</p>
              ))}
            </div>
            
            {msg.sources && msg.sources.length > 0 && (
              <div className="flex flex-wrap gap-2 mt-3 ml-1">
                {msg.sources.map((src, j) => (
                  <button 
                    key={j} 
                    className="flex items-center gap-2 px-2.5 py-1.5 rounded-md bg-muted/20 border border-border/40 text-[10px] hover:bg-muted/40 hover:border-primary/30 transition-all group backdrop-blur-sm"
                    onClick={() => {
                      if (src.url) window.open(src.url, '_blank')
                    }}
                  >
                    <div className="w-3.5 h-3.5 rounded bg-background/50 flex items-center justify-center shrink-0 border border-border/30">
                      {src.url ? (
                        <Globe className="w-2.5 h-2.5 text-muted-foreground group-hover:text-primary transition-colors" />
                      ) : (
                        <FileText className="w-2.5 h-2.5 text-muted-foreground group-hover:text-primary transition-colors" />
                      )}
                    </div>
                    <span className="font-medium truncate max-w-[140px] text-muted-foreground group-hover:text-foreground transition-colors font-mono">
                      {src.name}
                    </span>
                    {src.page && <span className="text-muted-foreground/60 font-mono">P.{src.page}</span>}
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
        
        {/* Loading indicator */}
        {isLoading && (
          <div className="flex items-start">
            <div className="px-5 py-4 rounded-2xl rounded-bl-none bg-card border border-border/50 backdrop-blur-md">
              <div className="flex items-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin text-primary" />
                <span className="text-sm text-muted-foreground">Thinking...</span>
              </div>
            </div>
          </div>
        )}
        
        <div ref={messagesEndRef} />
      </div>

      {/* Suggested Queries (show when few messages) */}
      {agentMessages.length === 0 && !isLoading && (
        <div className="px-4 pb-4">
          <p className="text-xs text-muted-foreground mb-2 font-mono">Suggested queries:</p>
          <div className="flex flex-wrap gap-2">
            {SUGGESTED_QUERIES.map((query, i) => (
              <button
                key={i}
                onClick={() => handleSuggestedQuery(query)}
                className="px-3 py-1.5 text-xs rounded-full bg-muted/30 border border-border/40 hover:bg-muted/50 hover:border-primary/30 transition-all text-muted-foreground hover:text-foreground"
              >
                {query.length > 50 ? query.substring(0, 50) + "..." : query}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Input Area */}
      <div className="p-4 bg-background/50 backdrop-blur-xl sticky bottom-0 z-10 w-full border-t border-border/20">
        <div className="relative max-w-3xl mx-auto">
          {/* Rate limit warning */}
          {isRateLimited && (
            <div className="mb-2 px-3 py-2 rounded-lg bg-amber-500/10 border border-amber-500/20 text-amber-500 text-xs flex items-center gap-2">
              <Clock className="w-3.5 h-3.5" />
              <span>Rate limit reached. {retryTime && `Retry in ${retryTime}`}</span>
            </div>
          )}

          {/* Agent error display */}
          {agentError && (
            <div className="mb-2 px-3 py-2 rounded-lg bg-destructive/10 border border-destructive/20 text-destructive text-xs flex items-center gap-2">
              <AlertCircle className="w-3.5 h-3.5" />
              <span>{agentError}</span>
            </div>
          )}

          <div className={cn(
            "relative bg-card/80 border border-border/60 focus-within:border-primary/40 focus-within:ring-1 focus-within:ring-primary/10 rounded-xl shadow-lg transition-all overflow-hidden neon-border",
            (isLoading || isRateLimited) && "opacity-80 pointer-events-none"
          )}>
            <Textarea 
              placeholder={
                !isAuthenticated 
                  ? "Login to ask questions about your documents..." 
                  : isRateLimited 
                    ? "Rate limit reached. Please wait..." 
                    : "Ask a question about your documents..."
              } 
              className="min-h-[60px] max-h-[200px] bg-transparent border-none focus-visible:ring-0 resize-none py-4 px-4 pr-12 text-sm font-medium placeholder:text-muted-foreground/50"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isLoading || isRateLimited}
            />
            
            <div className="flex items-center justify-between px-3 pb-3 pt-1 border-t border-border/20 bg-muted/5">
              <div className="flex items-center gap-1">
                <Button variant="ghost" size="icon" className="h-8 w-8 text-muted-foreground hover:text-foreground hover:bg-white/5">
                  <Paperclip className="w-4 h-4" />
                </Button>
                <Button 
                  variant="ghost" 
                  size="sm" 
                  className={cn(
                    "h-8 text-xs gap-2 hover:bg-white/5 font-normal",
                    useWebSearch ? "text-primary" : "text-muted-foreground hover:text-foreground"
                  )}
                  onClick={() => setUseWebSearch(!useWebSearch)}
                >
                  <Globe className="w-3.5 h-3.5" />
                  Web Search
                  <span className={cn(
                    "text-[10px] px-1 rounded",
                    useWebSearch ? "bg-primary/20" : "bg-muted"
                  )}>
                    {useWebSearch ? "ON" : "OFF"}
                  </span>
                </Button>
              </div>
              
              <Button 
                size="sm" 
                className="h-8 w-8 p-0 rounded-lg shrink-0 bg-primary text-primary-foreground hover:bg-primary/90 shadow-[0_0_10px_rgba(var(--primary),0.4)]" 
                disabled={!input.trim() || isLoading || isRateLimited || !isAuthenticated}
                onClick={handleSend}
              >
                {isLoading ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Send className="w-3.5 h-3.5" />
                )}
              </Button>
            </div>
          </div>
          <div className="text-center mt-3">
             <span className="text-[10px] text-muted-foreground/40 font-mono tracking-wider uppercase">
               {isLoading 
                 ? "Neural Processing..." 
                 : isRateLimited 
                   ? `Rate Limited ${retryTime ? `• ${retryTime}` : ""}`
                   : isAuthenticated 
                     ? "SAGE v2.0 • Neural Cortex Active" 
                     : "SAGE v2.0 • Login Required"
               }
             </span>
          </div>
        </div>
      </div>
    </div>
  )
}
