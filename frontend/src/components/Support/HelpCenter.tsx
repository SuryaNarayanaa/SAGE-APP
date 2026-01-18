import React from "react";
import { Button } from "@/components/ui/button";
import { Search, FileText, BookOpen, MessageCircle, PlayCircle } from "lucide-react";
import { useNavigate } from "react-router-dom";

export function HelpCenter() {
  const navigate = useNavigate();

  const categories = [
    { icon: FileText, title: "Getting Started", desc: "Account setup, workspace creation, and first steps." },
    { icon: Zap, title: "Document Processing", desc: "Supported formats, upload limits, and OCR capabilities." },
    { icon: BookOpen, title: "Querying & RAG", desc: "How to write effective prompts and understand citations." },
    { icon: BarChart, title: "Knowledge Graph", desc: "Navigating and visualizing your data connections." },
    { icon: Users, title: "Team Management", desc: "Inviting members, roles, and permissions." },
    { icon: CreditCard, title: "Billing & Plans", desc: "Pricing tiers, quotas, and subscription management." }
  ];

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="text-center mb-12 space-y-4">
        <h1 className="text-4xl font-bold">How can we help you?</h1>
        <p className="text-muted-foreground text-lg">Search our knowledge base or browse categories below.</p>
        
        <div className="max-w-2xl mx-auto relative mt-6">
          <Search className="absolute left-4 top-3.5 w-5 h-5 text-muted-foreground" />
          <input 
            type="text" 
            placeholder="Search for answers..." 
            className="w-full pl-12 pr-4 py-3 rounded-xl border border-border bg-muted/30 focus:bg-background focus:ring-2 ring-primary/20 transition-all outline-none"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-12">
        {categories.map((cat, i) => (
          <div key={i} className="p-6 rounded-xl border border-border/50 hover:border-primary/50 hover:bg-primary/5 transition-all cursor-pointer group">
            <cat.icon className="w-8 h-8 text-primary mb-4 group-hover:scale-110 transition-transform" />
            <h3 className="font-semibold text-lg mb-2">{cat.title}</h3>
            <p className="text-muted-foreground text-sm">{cat.desc}</p>
          </div>
        ))}
      </div>

      <div className="bg-muted/30 rounded-2xl p-8 flex flex-col md:flex-row items-center justify-between gap-6">
        <div>
          <h2 className="text-2xl font-bold mb-2">Still need help?</h2>
          <p className="text-muted-foreground">Our support team is available 24/7 for Enterprise customers.</p>
        </div>
        <div className="flex gap-4">
           <Button variant="outline" onClick={() => navigate("/tutorials")}>
             <PlayCircle className="w-4 h-4 mr-2" />
             Video Tutorials
           </Button>
           <Button onClick={() => navigate("/support")}>
             <MessageCircle className="w-4 h-4 mr-2" />
             Contact Support
           </Button>
        </div>
      </div>
    </div>
  );
}

import { Zap, BarChart, Users, CreditCard } from "lucide-react";
