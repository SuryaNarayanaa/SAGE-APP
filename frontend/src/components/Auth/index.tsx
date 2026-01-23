import * as React from "react"
import { ArrowRight, Github, Mail, Lock, User, Loader2, UserX } from "lucide-react"
import { useAuthActions } from "@convex-dev/auth/react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { SageLogo } from "@/components/ui/icons"

type AuthFlow = "signIn" | "signUp";

interface AuthPageProps {
  onSuccess?: () => void;
}

export function AuthPage({ onSuccess }: AuthPageProps) {
  const { signIn } = useAuthActions();
  const [flow, setFlow] = React.useState<AuthFlow>("signIn");
  const [isLoading, setIsLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const handlePasswordAuth = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setIsLoading(true);
    setError(null);
    
    try {
      const formData = new FormData(e.currentTarget);
      formData.set("flow", flow);
      
      const result = await signIn("password", formData);
      
      if (result?.signingIn === false) {
        // Sign-in failed
        setError("Invalid credentials. Please try again.");
      } else {
        onSuccess?.();
      }
    } catch (err) {
      console.error("Auth error:", err);
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setIsLoading(false);
    }
  };

  const handleOAuthSignIn = async (provider: "github" | "google") => {
    setIsLoading(true);
    setError(null);
    
    try {
      await signIn(provider);
      // OAuth redirects, so we don't need to handle success here
    } catch (err) {
      console.error("OAuth error:", err);
      setError(err instanceof Error ? err.message : `${provider} sign-in failed`);
      setIsLoading(false);
    }
  };

  const handleGuestSignIn = async () => {
    setIsLoading(true);
    setError(null);
    
    try {
      await signIn("anonymous");
      onSuccess?.();
    } catch (err) {
      console.error("Guest sign-in error:", err);
      setError(err instanceof Error ? err.message : "Guest sign-in failed");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-background p-4 relative overflow-hidden">
      {/* Cinematic Background */}
      <div className="absolute inset-0 bg-grid-pattern opacity-[0.03]" />
      <div className="absolute top-0 left-0 w-full h-full overflow-hidden -z-10">
        <div className="absolute top-[-20%] left-[-10%] w-[50%] h-[50%] bg-primary/10 rounded-full blur-[150px] animate-pulse" />
        <div className="absolute bottom-[-20%] right-[-10%] w-[50%] h-[50%] bg-secondary/10 rounded-full blur-[150px] animate-pulse delay-700" />
      </div>

      <Card className="w-full max-w-md border-border/40 bg-card/60 backdrop-blur-2xl shadow-2xl glass-panel animate-enter">
        <CardHeader className="space-y-6 text-center pb-8">
          <div className="flex justify-center">
            <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-primary/20 to-transparent flex items-center justify-center shadow-[0_0_30px_rgba(var(--primary),0.15)] border border-primary/20 relative group">
              <div className="absolute inset-0 rounded-2xl border border-primary/40 opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
              <SageLogo className="w-10 h-10 text-primary drop-shadow-[0_0_8px_rgba(var(--primary),0.6)]" />
            </div>
          </div>
          <div className="space-y-2">
            <CardTitle className="text-2xl font-bold tracking-tight">
              {flow === "signIn" ? "Welcome Back" : "Create Account"}
            </CardTitle>
            <CardDescription className="text-muted-foreground/80 font-medium">
              {flow === "signIn" 
                ? "Sign in to access the SAGE platform." 
                : "Join SAGE to get started."}
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent className="space-y-6">
          {/* OAuth Buttons */}
          <div className="grid grid-cols-2 gap-4">
            <Button 
              variant="outline" 
              className="bg-background/20 border-border/40 hover:bg-background/40 h-10" 
              disabled={isLoading}
              onClick={() => handleOAuthSignIn("github")}
            >
              <Github className="w-4 h-4 mr-2" />
              GitHub
            </Button>
            <Button 
              variant="outline" 
              className="bg-background/20 border-border/40 hover:bg-background/40 h-10" 
              disabled={isLoading}
              onClick={() => handleOAuthSignIn("google")}
            >
              <Mail className="w-4 h-4 mr-2" />
              Google
            </Button>
          </div>
          
          <div className="relative">
            <div className="absolute inset-0 flex items-center">
              <span className="w-full border-t border-border/30" />
            </div>
            <div className="relative flex justify-center text-[10px] uppercase tracking-widest font-mono">
              <span className="bg-background/0 px-2 text-muted-foreground backdrop-blur-xl">Or continue with email</span>
            </div>
          </div>

          {error && (
            <div className="bg-destructive/10 border border-destructive/20 rounded-lg p-3 text-sm text-destructive">
              {error}
            </div>
          )}

          {/* Password Form */}
          <form className="space-y-4" onSubmit={handlePasswordAuth}>
            {flow === "signUp" && (
              <div className="space-y-2">
                <div className="relative group">
                  <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground group-focus-within:text-primary transition-colors" />
                  <Input 
                    name="name"
                    placeholder="Full Name" 
                    className="pl-10 bg-background/30 border-border/40 h-10 transition-all focus-visible:bg-background/50" 
                    disabled={isLoading}
                    required 
                  />
                </div>
              </div>
            )}
            <div className="space-y-2">
              <div className="relative group">
                <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground group-focus-within:text-primary transition-colors" />
                <Input 
                  name="email"
                  type="email" 
                  placeholder="name@example.com" 
                  className="pl-10 bg-background/30 border-border/40 h-10 transition-all focus-visible:bg-background/50" 
                  disabled={isLoading}
                  required 
                />
              </div>
            </div>
            <div className="space-y-2">
              <div className="relative group">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground group-focus-within:text-primary transition-colors" />
                <Input 
                  name="password"
                  type="password" 
                  placeholder="Password (min 8 characters)" 
                  className="pl-10 bg-background/30 border-border/40 h-10 transition-all focus-visible:bg-background/50" 
                  disabled={isLoading}
                  minLength={8}
                  required 
                />
              </div>
            </div>
            <Button 
              type="submit" 
              className="w-full h-10 shadow-[0_0_20px_rgba(var(--primary),0.3)] bg-primary hover:bg-primary/90 text-primary-foreground font-semibold tracking-wide transition-all hover:scale-[1.02]"
              disabled={isLoading}
            >
              {isLoading ? (
                <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Processing...</>
              ) : (
                <>{flow === "signIn" ? "Sign In" : "Create Account"}<ArrowRight className="w-4 h-4 ml-2" /></>
              )}
            </Button>
          </form>
        </CardContent>
        <CardFooter className="flex flex-col space-y-4 pt-2">
          {/* Continue as Guest */}
          <Button 
            variant="ghost" 
            className="w-full h-10 text-muted-foreground hover:text-foreground hover:bg-background/40" 
            disabled={isLoading}
            onClick={handleGuestSignIn}
          >
            <UserX className="w-4 h-4 mr-2" />
            Continue as Guest
          </Button>
          
          <p className="text-xs text-center text-muted-foreground">
            {flow === "signIn" ? "Don't have an account?" : "Already have an account?"}{" "}
            <button 
              onClick={() => {
                setFlow(flow === "signIn" ? "signUp" : "signIn");
                setError(null);
              }}
              className="text-primary font-bold hover:underline underline-offset-4"
              disabled={isLoading}
            >
              {flow === "signIn" ? "Sign Up" : "Sign In"}
            </button>
          </p>
        </CardFooter>
      </Card>

      {/* Trust Badge */}
      <div className="absolute bottom-8 flex items-center gap-3 px-5 py-2.5 rounded-full bg-background/40 border border-white/5 backdrop-blur-md shadow-lg">
        <Badge variant="secondary" className="bg-emerald-500/10 text-emerald-500 border-none text-[9px] uppercase tracking-widest font-bold font-mono">Secured</Badge>
        <span className="text-[10px] text-muted-foreground font-medium tracking-wide">End-to-End Encryption</span>
      </div>
    </div>
  )
}
