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

export function AskSage() {
  const [input, setInput] = React.useState("")
  
  const suggestedQueries = [
    "What are the key financial risks mentioned in the Q4 report?",
    "Summarize the project roadmap for 2026",
    "Find all mentions of 'Strategic AI' in my documents",
    "Explain the relationship between the Alpha specs and the roadmap"
  ]

  const messages = [
    { 
      role: "user", 
      content: "What are the main goals for Q4 according to the finance report?" 
    },
    { 
      role: "assistant", 
      content: "Based on the **Q4 Finance Report.pdf**, the main goals for the fourth quarter are focused on three primary areas:\n\n1. **Revenue Growth**: Targeting a 15% increase in recurring revenue through expansion of Pro Tier features.\n2. **Operational Efficiency**: Reducing infrastructure costs by 10% by migrating to optimized storage solutions.\n3. **Market Expansion**: Launching the SAGE Beta in the European market by mid-November.\n\nThese goals are supported by the strategic initiative 'Goal Driven Enterprise' detailed on page 14 of the report.",
      sources: [
        { name: "Q4 Finance Report.pdf", page: 14, snippet: "The primary objectives for Q4 focus on scaling our SaaS infrastructure..." },
        { name: "Strategic Plan 2026.pdf", page: 2, snippet: "European expansion remains a top priority for the end of fiscal year." }
      ]
    }
  ]

  return (
    <div className="flex flex-col h-[calc(100vh-140px)] max-w-4xl mx-auto w-full relative">
      {/* Chat Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-8 scrollbar-hide">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center space-y-8 animate-enter">
            <div className="w-16 h-16 rounded-2xl bg-primary/5 flex items-center justify-center border border-primary/10 shadow-[0_0_30px_rgba(var(--primary),0.1)]">
              <SageLogo className="w-8 h-8 text-primary" />
            </div>
            <div className="space-y-2 max-w-md">
              <h3 className="text-xl font-medium tracking-tight">Neural Query</h3>
              <p className="text-muted-foreground text-sm leading-relaxed">
                SAGE retrieves context from your documents and knowledge graph to provide accurate, cited answers.
              </p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full max-w-2xl">
              {suggestedQueries.map((query, i) => (
                <button 
                  key={i}
                  className="p-4 text-left text-xs rounded-xl border border-border/40 bg-card/50 hover:bg-muted/50 hover:border-border transition-all group backdrop-blur-sm"
                  style={{ animationDelay: `${i * 100}ms` }}
                >
                  <span className="flex items-start justify-between gap-2 font-medium opacity-80 group-hover:opacity-100">
                    {query}
                  </span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg, i) => (
            <div key={i} className={cn(
              "flex flex-col max-w-[85%]",
              msg.role === "user" ? "ml-auto items-end" : "items-start"
            )}>
              <div className={cn(
                "px-5 py-4 rounded-2xl text-sm leading-relaxed shadow-sm border",
                msg.role === "user" 
                  ? "bg-primary/10 border-primary/20 text-primary-foreground rounded-br-none" 
                  : "bg-card border-border/50 text-foreground rounded-bl-none backdrop-blur-md"
              )}>
                {msg.content.split('\n').map((line, j) => (
                  <p key={j} className={j > 0 ? "mt-3" : ""}>{line}</p>
                ))}
              </div>
              
              {msg.sources && (
                <div className="flex flex-wrap gap-2 mt-3 ml-1">
                  {msg.sources.map((src, j) => (
                    <button key={j} className="flex items-center gap-2 px-2.5 py-1.5 rounded-md bg-muted/20 border border-border/40 text-[10px] hover:bg-muted/40 hover:border-primary/30 transition-all group backdrop-blur-sm">
                      <div className="w-3.5 h-3.5 rounded bg-background/50 flex items-center justify-center shrink-0 border border-border/30">
                        <Info className="w-2.5 h-2.5 text-muted-foreground group-hover:text-primary transition-colors" />
                      </div>
                      <span className="font-medium truncate max-w-[140px] text-muted-foreground group-hover:text-foreground transition-colors font-mono">{src.name}</span>
                      <span className="text-muted-foreground/60 font-mono">P.{src.page}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {/* Input Area */}
      <div className="p-4 bg-background/50 backdrop-blur-xl sticky bottom-0 z-10 w-full border-t border-border/20">
        <div className="relative max-w-3xl mx-auto">
          <div className="relative bg-card/80 border border-border/60 focus-within:border-primary/40 focus-within:ring-1 focus-within:ring-primary/10 rounded-xl shadow-lg transition-all overflow-hidden neon-border">
            <Textarea 
              placeholder="Ask a question about your documents..." 
              className="min-h-[60px] max-h-[200px] bg-transparent border-none focus-visible:ring-0 resize-none py-4 px-4 pr-12 text-sm font-medium placeholder:text-muted-foreground/50"
              value={input}
              onChange={(e) => setInput(e.target.value)}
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
              
              <Button size="sm" className="h-8 w-8 p-0 rounded-lg shrink-0 bg-primary text-primary-foreground hover:bg-primary/90 shadow-[0_0_10px_rgba(var(--primary),0.4)]" disabled={!input}>
                <Send className="w-3.5 h-3.5" />
              </Button>
            </div>
          </div>
          <div className="text-center mt-3">
             <span className="text-[10px] text-muted-foreground/40 font-mono tracking-wider uppercase">SAGE v2.0 • Neural Cortex Active</span>
          </div>
        </div>
      </div>
    </div>
  )
}
