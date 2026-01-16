import * as React from "react"
import { 
  Send, 
  Paperclip, 
  Globe, 
  Loader2,
  AlertCircle,
  FileText
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "@/lib/utils"
import { useAuth } from "@/providers/AuthProvider"

/**
 * ASK SAGE COMPONENT - Connected to AI Service
 */

interface Message {
  role: "user" | "assistant"
  content: string
  sources?: Array<{
    name: string
    page?: number
    snippet?: string
    url?: string
  }>
  error?: boolean
}

interface AskSageProps {
  // Optional document filter
  documentIds?: string[]
}

export function AskSage({ documentIds }: AskSageProps) {
  const [input, setInput] = React.useState("")
  const [messages, setMessages] = React.useState<Message[]>([
    { 
      role: "assistant", 
      content: "Hello! I am SAGE. I can help you analyze your documents and answer complex questions using your knowledge graph.\n\nHow can I assist you today?",
    }
  ])
  const [isProcessing, setIsProcessing] = React.useState(false)
  const [useWebSearch, setUseWebSearch] = React.useState(true)
  const messagesEndRef = React.useRef<HTMLDivElement>(null)
  
  const { userId, isAuthenticated } = useAuth()

  // Suggested queries
  const suggestedQueries = [
    "What are the key financial risks mentioned in the Q4 report?",
    "Summarize the project roadmap for 2026",
    "Find all mentions of 'Strategic AI' in my documents",
    "Explain the relationship between the Alpha specs and the roadmap"
  ]

  // Auto scroll to bottom
  React.useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages])

  const handleSend = async () => {
    if (!input.trim() || isProcessing) return
    
    const question = input.trim()
    setInput("")
    setIsProcessing(true)

    // Add user message
    setMessages(prev => [...prev, { role: "user", content: question }])

    try {
      if (!isAuthenticated || !userId) {
        // Demo mode - simulate response
        await new Promise(resolve => setTimeout(resolve, 1500))
        setMessages(prev => [...prev, { 
          role: "assistant", 
          content: `I've analyzed your Knowledge Base regarding "${question}".\n\nTo get real AI-powered answers, please log in first. The system will then use Neo4j graph search and vector embeddings to find relevant information from your documents.`,
          sources: [
            { name: "Demo Mode", snippet: "Login to enable full AI capabilities" }
          ]
        }])
        setIsProcessing(false)
        return
      }

      // Real AI query via direct API
      const response = await fetch("http://localhost:8000/query/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          userId: userId.toString(),
          question,
          documentIds: documentIds,
          useWebSearch
        })
      });

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const result = await response.json();

      // Format sources from citations
      const sources = result.citations?.map((citation: any) => ({
        name: citation.sourceFile || "Unknown Source",
        page: citation.pageNumber,
        snippet: citation.snippet,
        url: citation.url,
      })) || []

      setMessages(prev => [...prev, { 
        role: "assistant", 
        content: result.answer,
        sources
      }])

    } catch (error) {
      console.error("Query failed:", error)
      
      // Check if it's a connection error to AI service
      const errorMessage = error instanceof Error ? error.message : "Unknown error"
      const isConnectionError = errorMessage.includes("fetch") || errorMessage.includes("network")
      
      setMessages(prev => [...prev, { 
        role: "assistant", 
        content: isConnectionError 
          ? "I couldn't connect to the AI service. Please make sure the AI service is running on http://localhost:8000.\n\nTo start the AI service:\n```\ncd ai_service\npip install -e .[dev]\nuvicorn src.api.main:app --reload\n```"
          : `I encountered an error while processing your question: ${errorMessage}`,
        error: true
      }])
    } finally {
      setIsProcessing(false)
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

  return (
    <div className="flex flex-col h-[calc(100vh-140px)] max-w-4xl mx-auto w-full relative">
      {/* Chat Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-8 scrollbar-hide">
        {messages.map((msg, i) => (
          <div key={i} className={cn(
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
        {isProcessing && (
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
      {messages.length <= 2 && !isProcessing && (
        <div className="px-4 pb-4">
          <p className="text-xs text-muted-foreground mb-2 font-mono">Suggested queries:</p>
          <div className="flex flex-wrap gap-2">
            {suggestedQueries.map((query, i) => (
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
          <div className={cn(
            "relative bg-card/80 border border-border/60 focus-within:border-primary/40 focus-within:ring-1 focus-within:ring-primary/10 rounded-xl shadow-lg transition-all overflow-hidden neon-border",
            isProcessing && "opacity-80 pointer-events-none"
          )}>
            <Textarea 
              placeholder={isAuthenticated ? "Ask a question about your documents..." : "Login to ask questions about your documents..."} 
              className="min-h-[60px] max-h-[200px] bg-transparent border-none focus-visible:ring-0 resize-none py-4 px-4 pr-12 text-sm font-medium placeholder:text-muted-foreground/50"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isProcessing}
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
                disabled={!input.trim() || isProcessing}
                onClick={handleSend}
              >
                {isProcessing ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Send className="w-3.5 h-3.5" />
                )}
              </Button>
            </div>
          </div>
          <div className="text-center mt-3">
             <span className="text-[10px] text-muted-foreground/40 font-mono tracking-wider uppercase">
               {isProcessing ? "Neural Processing..." : isAuthenticated ? "SAGE v2.0 • Neural Cortex Active" : "SAGE v2.0 • Demo Mode"}
             </span>
          </div>
        </div>
      </div>
    </div>
  )
}
