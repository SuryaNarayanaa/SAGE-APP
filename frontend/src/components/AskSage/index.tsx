import * as React from "react"
import { 
  Send, 
  Paperclip, 
  Globe, 
  Info,
  ChevronDown
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "@/lib/utils"
import { SageLogo } from "@/components/ui/icons"

/**
 * REFACTORED ASK SAGE COMPONENT
 * STABLE VERSION: 2026-01-15 17:33
 */

export function AskSage() {
  const [input, setInput] = React.useState("")
  const [messages, setMessages] = React.useState<any[]>([
    { 
      role: "assistant", 
      content: "Hello! I am SAGE. I can help you analyze your documents and answer complex questions using your knowledge graph.\n\nHow can I assist you today?",
    }
  ])
  const [isProcessing, setIsProcessing] = React.useState(false)
  
  const suggestedQueries = [
    "What are the key financial risks mentioned in the Q4 report?",
    "Summarize the project roadmap for 2026",
    "Find all mentions of 'Strategic AI' in my documents",
    "Explain the relationship between the Alpha specs and the roadmap"
  ]

  const handleSend = async () => {
    if (!input.trim() || isProcessing) return
    
    const question = input
    setInput("")
    setIsProcessing(true)

    // Optimistic update
    setMessages(prev => [...prev, { role: "user", content: question }])

    // Simulate AI thinking
    setTimeout(() => {
      setMessages(prev => [...prev, { 
        role: "assistant", 
        content: `I've analyzed your Knowledge Base regarding "${question}". In a real deployment, I would query the Neo4j graph and vector index here.\n\nFor now, I'm operating in High-Fidelity UI mode.`,
        sources: [
          { name: "System_Architecture.pdf", page: 1, snippet: "The SAGE neural cortex coordinates between vector and graph indices..." }
        ]
      }])
      setIsProcessing(false)
    }, 1500)
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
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
                : "bg-card border-border/50 text-foreground rounded-bl-none backdrop-blur-md"
            )}>
              {msg.content.split('\n').map((line: string, j: number) => (
                <p key={j} className={j > 0 ? "mt-3" : ""}>{line}</p>
              ))}
            </div>
            
            {msg.sources && (
              <div className="flex flex-wrap gap-2 mt-3 ml-1">
                {msg.sources.map((src: any, j: number) => (
                  <button key={j} className="flex items-center gap-2 px-2.5 py-1.5 rounded-md bg-muted/20 border border-border/40 text-[10px] hover:bg-muted/40 hover:border-primary/30 transition-all group backdrop-blur-sm">
                    <div className="w-3.5 h-3.5 rounded bg-background/50 flex items-center justify-center shrink-0 border border-border/30">
                      <Info className="w-2.5 h-2.5 text-muted-foreground group-hover:text-primary transition-colors" />
                    </div>
                    <span className="font-medium truncate max-w-[140px] text-muted-foreground group-hover:text-foreground transition-colors font-mono">{src.name}</span>
                    {src.page && <span className="text-muted-foreground/60 font-mono">P.{src.page}</span>}
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Input Area */}
      <div className="p-4 bg-background/50 backdrop-blur-xl sticky bottom-0 z-10 w-full border-t border-border/20">
        <div className="relative max-w-3xl mx-auto">
          <div className={cn(
            "relative bg-card/80 border border-border/60 focus-within:border-primary/40 focus-within:ring-1 focus-within:ring-primary/10 rounded-xl shadow-lg transition-all overflow-hidden neon-border",
            isProcessing && "opacity-80 pointer-events-none"
          )}>
            <Textarea 
              placeholder="Ask a question about your documents..." 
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
                <Button variant="ghost" size="sm" className="h-8 text-xs gap-2 text-muted-foreground hover:text-foreground hover:bg-white/5 font-normal">
                  <Globe className="w-3.5 h-3.5" />
                  Internet
                  <ChevronDown className="w-3 h-3 opacity-50" />
                </Button>
              </div>
              
              <Button 
                size="sm" 
                className="h-8 w-8 p-0 rounded-lg shrink-0 bg-primary text-primary-foreground hover:bg-primary/90 shadow-[0_0_10px_rgba(var(--primary),0.4)]" 
                disabled={!input.trim() || isProcessing}
                onClick={handleSend}
              >
                <Send className="w-3.5 h-3.5" />
              </Button>
            </div>
          </div>
          <div className="text-center mt-3">
             <span className="text-[10px] text-muted-foreground/40 font-mono tracking-wider uppercase">
               {isProcessing ? "Neural Processing..." : "SAGE v2.0 • Neural Cortex Active"}
             </span>
          </div>
        </div>
      </div>
    </div>
  )
}
