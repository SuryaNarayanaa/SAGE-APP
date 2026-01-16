import * as React from "react"
import { ArrowRight, Github, Mail, Lock, User, UserCircle, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { SageLogo } from "@/components/ui/icons"

interface AuthPageProps {
  mode: "login" | "register"
  onSwitch: () => void
  onSuccess: (email: string, name: string) => Promise<void>
}

export function AuthPage({ mode, onSwitch, onSuccess }: AuthPageProps) {
  const [email, setEmail] = React.useState("")
  const [name, setName] = React.useState("")
  const [isLoading, setIsLoading] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setIsLoading(true)
    setError(null)
    
    try {
      const displayName = mode === "register" ? name : email.split("@")[0]
      await onSuccess(email, displayName)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed")
    } finally {
      setIsLoading(false)
    }
  }

  const handleGuestAccess = async () => {
    setIsLoading(true)
    setError(null)
    
    try {
      // Create a guest session with a unique identifier
      const guestId = `guest_${Date.now()}`
      await onSuccess(`${guestId}@sage.local`, "Guest User")
    } catch (err) {
      setError(err instanceof Error ? err.message : "Guest access failed")
    } finally {
      setIsLoading(false)
    }
  }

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
              {mode === "login" ? "Welcome Back" : "Initialize Account"}
            </CardTitle>
            <CardDescription className="text-muted-foreground/80 font-medium">
              {mode === "login" 
                ? "Authenticate to access the neural cortex." 
                : "Join the SAGE enterprise network."}
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="grid grid-cols-2 gap-4">
            <Button variant="outline" className="bg-background/20 border-border/40 hover:bg-background/40 h-10" disabled={isLoading}>
              <Github className="w-4 h-4 mr-2" />
              Github
            </Button>
            <Button variant="outline" className="bg-background/20 border-border/40 hover:bg-background/40 h-10" disabled={isLoading}>
              <Mail className="w-4 h-4 mr-2" />
              Google
            </Button>
          </div>
          
          <div className="relative">
            <div className="absolute inset-0 flex items-center">
              <span className="w-full border-t border-border/30" />
            </div>
            <div className="relative flex justify-center text-[10px] uppercase tracking-widest font-mono">
              <span className="bg-background/0 px-2 text-muted-foreground backdrop-blur-xl">Or continue with</span>
            </div>
          </div>

          {error && (
            <div className="bg-destructive/10 border border-destructive/20 rounded-lg p-3 text-sm text-destructive">
              {error}
            </div>
          )}

          <form className="space-y-4" onSubmit={handleSubmit}>
            {mode === "register" && (
              <div className="space-y-2">
                <div className="relative group">
                  <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground group-focus-within:text-primary transition-colors" />
                  <Input 
                    placeholder="Full Name" 
                    className="pl-10 bg-background/30 border-border/40 h-10 transition-all focus-visible:bg-background/50" 
                    value={name}
                    onChange={(e) => setName(e.target.value)}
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
                  type="email" 
                  placeholder="name@enterprise.com" 
                  className="pl-10 bg-background/30 border-border/40 h-10 transition-all focus-visible:bg-background/50" 
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={isLoading}
                  required 
                />
              </div>
            </div>
            <div className="space-y-2">
              <div className="relative group">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground group-focus-within:text-primary transition-colors" />
                <Input 
                  type="password" 
                  placeholder="••••••••" 
                  className="pl-10 bg-background/30 border-border/40 h-10 transition-all focus-visible:bg-background/50" 
                  disabled={isLoading}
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
                <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Authenticating...</>
              ) : (
                <>{mode === "login" ? "AUTHENTICATE" : "REGISTER"}<ArrowRight className="w-4 h-4 ml-2" /></>
              )}
            </Button>
            
            <Button 
              type="button" 
              variant="ghost" 
              className="w-full text-muted-foreground hover:text-foreground font-mono text-xs"
              onClick={handleGuestAccess}
              disabled={isLoading}
            >
              <UserCircle className="w-4 h-4 mr-2" />
              CONTINUE_AS_GUEST
            </Button>
          </form>
        </CardContent>
        <CardFooter className="flex flex-col space-y-4 pt-2">
          <p className="text-xs text-center text-muted-foreground">
            {mode === "login" ? "New to the network?" : "Already connected?"}{" "}
            <button 
              onClick={onSwitch}
              className="text-primary font-bold hover:underline underline-offset-4"
              disabled={isLoading}
            >
              {mode === "login" ? "Initialize" : "Login"}
            </button>
          </p>
        </CardFooter>
      </Card>

      {/* Trust Badge */}
      <div className="absolute bottom-8 flex items-center gap-3 px-5 py-2.5 rounded-full bg-background/40 border border-white/5 backdrop-blur-md shadow-lg">
        <Badge variant="secondary" className="bg-emerald-500/10 text-emerald-500 border-none text-[9px] uppercase tracking-widest font-bold font-mono">Secured</Badge>
        <span className="text-[10px] text-muted-foreground font-medium tracking-wide">Enterprise-Grade Encryption</span>
      </div>
    </div>
  )
}
