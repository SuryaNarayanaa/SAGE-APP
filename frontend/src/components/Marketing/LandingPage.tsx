import React from "react";
import { Button } from "@/components/ui/button";
import { SageLogo } from "@/components/ui/icons";
import { useNavigate } from "react-router-dom";
import { ArrowRight, CheckCircle, Zap, Lock, BarChart } from "lucide-react";

export function LandingPage() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      {/* Header */}
      <header className="px-6 h-20 flex items-center justify-between border-b border-border/40 backdrop-blur-md sticky top-0 z-50">
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-primary/10 border border-primary/20 text-primary">
            <SageLogo className="w-6 h-6" />
          </div>
          <span className="text-xl font-bold tracking-tight">SAGE</span>
        </div>
        <div className="flex items-center gap-4">
          <Button variant="ghost" onClick={() => navigate("/login")}>
            Sign In
          </Button>
          <Button onClick={() => navigate("/register")}>
            Get Started
          </Button>
        </div>
      </header>

      {/* Hero Section */}
      <section className="flex-1 flex flex-col items-center justify-center py-20 px-6 text-center max-w-5xl mx-auto space-y-8">
        <div className="inline-flex items-center px-3 py-1 rounded-full bg-primary/10 text-primary text-xs font-medium tracking-wider uppercase mb-4">
          Enterprise AI Intelligence
        </div>
        <h1 className="text-5xl md:text-7xl font-extrabold tracking-tight bg-clip-text text-transparent bg-gradient-to-r from-foreground via-foreground/80 to-primary/50">
          Turn your documents into <br/> actionable intelligence.
        </h1>
        <p className="text-xl text-muted-foreground max-w-2xl mx-auto leading-relaxed">
          SAGE is the multimodal Graph RAG platform that understands your business data. 
          Upload PDFs, videos, and audio to build a queryable knowledge graph in seconds.
        </p>
        <div className="flex flex-col sm:flex-row items-center gap-4 pt-4">
          <Button size="lg" className="h-12 px-8 text-lg" onClick={() => navigate("/register")}>
            Start Free Trial <ArrowRight className="ml-2 w-5 h-5" />
          </Button>
          <Button size="lg" variant="outline" className="h-12 px-8 text-lg" onClick={() => navigate("/demo")}>
            View Demo
          </Button>
        </div>
      </section>

      {/* Features Grid */}
      <section className="py-20 bg-muted/30 px-6">
        <div className="max-w-6xl mx-auto grid grid-cols-1 md:grid-cols-3 gap-8">
          <FeatureCard 
            icon={<Zap className="w-8 h-8 text-yellow-500" />}
            title="Multimodal RAG"
            description="Process PDFs, Audio, Video, and Images. SAGE connects concepts across all your media types automatically."
          />
          <FeatureCard 
            icon={<BarChart className="w-8 h-8 text-blue-500" />}
            title="Knowledge Graph"
            description="Visualize hidden connections in your data. Our graph engine discovers relationships you didn't know existed."
          />
          <FeatureCard 
            icon={<Lock className="w-8 h-8 text-green-500" />}
            title="Enterprise Secure"
            description="Role-based access control, encrypted storage, and private LLM options ensure your data stays yours."
          />
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12 border-t border-border/40 px-6">
        <div className="max-w-6xl mx-auto flex flex-col md:flex-row justify-between items-center gap-6">
          <div className="flex items-center gap-2 text-muted-foreground">
            <SageLogo className="w-5 h-5" />
            <span className="font-semibold text-foreground">SAGE</span>
            <span>© 2026 SAGE AI Inc.</span>
          </div>
          <div className="flex gap-8 text-sm text-muted-foreground">
            <a href="#" className="hover:text-primary transition-colors">Privacy</a>
            <a href="#" className="hover:text-primary transition-colors">Terms</a>
            <a href="#" className="hover:text-primary transition-colors">Contact</a>
          </div>
        </div>
      </footer>
    </div>
  );
}

function FeatureCard({ icon, title, description }: { icon: React.ReactNode, title: string, description: string }) {
  return (
    <div className="p-8 rounded-2xl bg-background border border-border/50 shadow-sm hover:shadow-md transition-all hover:border-primary/20 group">
      <div className="mb-4 p-3 rounded-lg bg-muted w-fit group-hover:bg-primary/10 transition-colors">
        {icon}
      </div>
      <h3 className="text-xl font-bold mb-3">{title}</h3>
      <p className="text-muted-foreground leading-relaxed">
        {description}
      </p>
    </div>
  );
}
