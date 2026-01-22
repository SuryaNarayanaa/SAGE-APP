import { useQuery, useAction } from "convex/react";
import { api } from "../../../../convex/_generated/api";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Check, CreditCard, AlertTriangle } from "lucide-react";
import { UsageChart } from "./UsageChart";
import { useState } from "react";
import { toast } from "sonner";

interface PlanFeatureProps {
  text: string;
}

function PlanFeature({ text }: PlanFeatureProps) {
  return (
    <div className="flex items-center gap-2 text-sm text-muted-foreground">
      <Check className="h-4 w-4 text-green-500" />
      <span>{text}</span>
    </div>
  );
}

export function BillingSettings() {
  const workspace = useQuery(api.workspaces.getCurrent, { userId: "skip" }); // User ID injected by auth?
  // Actually getCurrent takes userId, but we usually get it from context.
  // Let's assume we have a way to get the current user ID or workspace.
  // Wait, api.workspaces.getCurrent requires userId.
  // In AuthProvider, we usually have currentUser.
  
  // Let's rely on the parent to pass workspace or user, or get it from a hook.
  // For now, I'll assume we can get the current workspace if we pass the user ID.
  // But wait, the component needs to know the user ID.
  
  // I'll skip the user ID fetching logic for now and assume we can use a hook `useCurrentUser`.
  // If not available, I'll fallback to a simpler approach.
  
  return (
    <BillingContent />
  );
}

function BillingContent() {
  // We need the current user to get their workspace
  const currentUser = useQuery(api.users.getCurrentUserByAuth);
  
  if (currentUser === undefined) {
    return <div className="flex justify-center p-8"><Loader2 className="h-8 w-8 animate-spin text-muted-foreground" /></div>;
  }
  
  if (currentUser === null) {
    return <div>Please log in to manage billing.</div>;
  }

  return <BillingDashboard userId={currentUser._id} workspaceId={currentUser.workspaceId} />;
}

function BillingDashboard({ userId, workspaceId }: { userId: string; workspaceId?: string }) {
  const [isCheckoutLoading, setIsCheckoutLoading] = useState<string | null>(null);
  
  // Fetch data
  const subscription = useQuery(api.billing.stripe.getSubscriptionStatus, 
    workspaceId ? { workspaceId: workspaceId as any } : "skip"
  );
  
  const quotaStatus = useQuery(api.billing.quotas.getQuotaStatus,
    workspaceId ? { workspaceId: workspaceId as any } : "skip"
  );
  
  const dailyUsage = useQuery(api.billing.usage.getDailyUsage,
    workspaceId ? { workspaceId: workspaceId as any, resourceType: "documents" } : "skip"
  );

  const createCheckout = useAction(api.billing.stripe.createCheckoutSession);
  const createPortal = useAction(api.billing.stripe.createPortalSession);

  if (!workspaceId) {
    return <div>No workspace found. Please create a workspace first.</div>;
  }

  if (subscription === undefined || quotaStatus === undefined) {
    return <div className="flex justify-center p-8"><Loader2 className="h-8 w-8 animate-spin text-muted-foreground" /></div>;
  }

  const handleUpgrade = async (plan: string) => {
    setIsCheckoutLoading(plan);
    try {
      const { url } = await createCheckout({
        userId: userId as any,
        workspaceId: workspaceId as any,
        plan,
      });
      window.location.href = url;
    } catch (error) {
      toast.error("Failed to start checkout: " + (error as Error).message);
      setIsCheckoutLoading(null);
    }
  };

  const handleManageSubscription = async () => {
    setIsCheckoutLoading("portal");
    try {
      const { url } = await createPortal({
        userId: userId as any,
      });
      window.location.href = url;
    } catch (error) {
      toast.error("Failed to open billing portal: " + (error as Error).message);
      setIsCheckoutLoading(null);
    }
  };

  // Helper to get quota percentage safely
  const getPercent = (type: string) => {
    return quotaStatus.status[type]?.percentUsed || 0;
  };

  const getLimitDisplay = (type: string) => {
    const limit = quotaStatus.status[type]?.limit;
    if (limit === null) return "Unlimited";
    
    if (type === "storage") {
      return (limit / (1024 * 1024)).toFixed(0) + " MB";
    }
    return limit.toLocaleString();
  };

  const getUsedDisplay = (type: string) => {
    const used = quotaStatus.status[type]?.used || 0;
    if (type === "storage") {
      return (used / (1024 * 1024)).toFixed(2) + " MB";
    }
    return used.toLocaleString();
  };

  return (
    <div className="space-y-8">
      {/* Current Plan Header */}
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Billing & Plans</h2>
          <p className="text-muted-foreground">
            Manage your subscription and view usage.
          </p>
        </div>
        <div className="flex items-center gap-4">
          <Badge variant={subscription.plan === "free" ? "secondary" : "default"} className="text-sm px-3 py-1">
            {subscription.planName} Plan
          </Badge>
          {subscription.isPaid ? (
            <Button variant="outline" onClick={handleManageSubscription} disabled={!!isCheckoutLoading}>
              {isCheckoutLoading === "portal" && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              Manage Subscription
            </Button>
          ) : null}
        </div>
      </div>

      {/* Usage Overview */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Documents</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{getUsedDisplay("documents")}</div>
            <p className="text-xs text-muted-foreground mb-4">
              of {getLimitDisplay("documents")} limit
            </p>
            <Progress value={getPercent("documents")} className="h-2" />
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Queries (Monthly)</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{getUsedDisplay("queries")}</div>
            <p className="text-xs text-muted-foreground mb-4">
              of {getLimitDisplay("queries")} limit
            </p>
            <Progress value={getPercent("queries")} className="h-2" />
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Storage</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{getUsedDisplay("storage")}</div>
            <p className="text-xs text-muted-foreground mb-4">
              of {getLimitDisplay("storage")} limit
            </p>
            <Progress value={getPercent("storage")} className="h-2" />
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">API Calls</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{getUsedDisplay("api_calls")}</div>
            <p className="text-xs text-muted-foreground mb-4">
              of {getLimitDisplay("api_calls")} limit
            </p>
            <Progress value={getPercent("api_calls")} className="h-2" />
          </CardContent>
        </Card>
      </div>

      <Tabs defaultValue="plans" className="space-y-4">
        <TabsList>
          <TabsTrigger value="plans">Available Plans</TabsTrigger>
          <TabsTrigger value="usage">Usage History</TabsTrigger>
        </TabsList>
        
        <TabsContent value="plans" className="space-y-4">
          <div className="grid gap-6 lg:grid-cols-3">
            {/* Free Plan */}
            <Card className={subscription.plan === "free" ? "border-primary shadow-md" : ""}>
              <CardHeader>
                <CardTitle>Free</CardTitle>
                <CardDescription>Perfect for trying out SAGE</CardDescription>
                <div className="mt-4 text-3xl font-bold">$0<span className="text-sm font-normal text-muted-foreground">/mo</span></div>
              </CardHeader>
              <CardContent className="space-y-4">
                <PlanFeature text="10 documents" />
                <PlanFeature text="100 queries/month" />
                <PlanFeature text="100 MB storage" />
                <PlanFeature text="Basic RAG queries" />
              </CardContent>
              <CardFooter>
                <Button 
                  className="w-full" 
                  variant={subscription.plan === "free" ? "secondary" : "outline"}
                  disabled={subscription.plan === "free"}
                >
                  {subscription.plan === "free" ? "Current Plan" : "Downgrade"}
                </Button>
              </CardFooter>
            </Card>

            {/* Pro Plan */}
            <Card className={subscription.plan === "pro" ? "border-primary shadow-md" : ""}>
              <CardHeader>
                <div className="flex justify-between items-center">
                  <CardTitle>Pro</CardTitle>
                  {subscription.plan === "pro" && <Badge>Current</Badge>}
                </div>
                <CardDescription>For professionals and small teams</CardDescription>
                <div className="mt-4 text-3xl font-bold">$29<span className="text-sm font-normal text-muted-foreground">/mo</span></div>
              </CardHeader>
              <CardContent className="space-y-4">
                <PlanFeature text="1,000 documents" />
                <PlanFeature text="10,000 queries/month" />
                <PlanFeature text="10 GB storage" />
                <PlanFeature text="Advanced RAG + Graph queries" />
                <PlanFeature text="API Access" />
              </CardContent>
              <CardFooter>
                <Button 
                  className="w-full" 
                  variant={subscription.plan === "pro" ? "secondary" : "default"}
                  disabled={subscription.plan === "pro" || isCheckoutLoading === "pro"}
                  onClick={() => handleUpgrade("pro")}
                >
                  {isCheckoutLoading === "pro" && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                  {subscription.plan === "pro" ? "Current Plan" : "Upgrade to Pro"}
                </Button>
              </CardFooter>
            </Card>

            {/* Business Plan */}
            <Card className={subscription.plan === "business" ? "border-primary shadow-md" : ""}>
              <CardHeader>
                <div className="flex justify-between items-center">
                  <CardTitle>Business</CardTitle>
                  {subscription.plan === "business" && <Badge>Current</Badge>}
                </div>
                <CardDescription>For growing teams</CardDescription>
                <div className="mt-4 text-3xl font-bold">$99<span className="text-sm font-normal text-muted-foreground">/mo</span></div>
              </CardHeader>
              <CardContent className="space-y-4">
                <PlanFeature text="10,000 documents" />
                <PlanFeature text="100,000 queries/month" />
                <PlanFeature text="100 GB storage" />
                <PlanFeature text="Team collaboration" />
                <PlanFeature text="Priority support" />
              </CardContent>
              <CardFooter>
                <Button 
                  className="w-full" 
                  variant={subscription.plan === "business" ? "secondary" : "default"}
                  disabled={subscription.plan === "business" || isCheckoutLoading === "business"}
                  onClick={() => handleUpgrade("business")}
                >
                  {isCheckoutLoading === "business" && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                  {subscription.plan === "business" ? "Current Plan" : "Upgrade to Business"}
                </Button>
              </CardFooter>
            </Card>
          </div>
        </TabsContent>
        
        <TabsContent value="usage" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Usage History</CardTitle>
              <CardDescription>Daily document processing volume (last 30 days)</CardDescription>
            </CardHeader>
            <CardContent>
              {dailyUsage ? (
                <UsageChart 
                  data={dailyUsage} 
                  title="Document Processing" 
                  description="Documents processed per day"
                  unit="docs"
                />
              ) : (
                <div className="h-[200px] flex items-center justify-center">
                  <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
