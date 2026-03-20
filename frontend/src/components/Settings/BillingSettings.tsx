import { useState } from "react";
import { useAction, useQuery } from "convex/react";
import { Loader2, Check } from "lucide-react";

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
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { UsageChart } from "./UsageChart";
import { toast } from "sonner";

function PlanFeature({ text }: { text: string }) {
  return (
    <div className="flex items-center gap-2 text-sm text-muted-foreground">
      <Check className="h-4 w-4 text-green-500" />
      <span>{text}</span>
    </div>
  );
}

export function BillingSettings() {
  const currentUser = useQuery(api.users.getCurrentUserByAuth);
  const [isCheckoutLoading, setIsCheckoutLoading] = useState<string | null>(null);

  const createCheckout = useAction(api.billing.stripe.createCheckoutSession);
  const createPortal = useAction(api.billing.stripe.createPortalSession);

  const workspaceId = currentUser?.workspaceId;
  const subscription = useQuery(
    api.billing.stripe.getSubscriptionStatus,
    workspaceId ? { workspaceId } : "skip"
  );
  const dailyUsage = useQuery(
    api.billing.usage.getDailyUsage,
    workspaceId ? { workspaceId, resourceType: "documents" } : "skip"
  );

  if (currentUser === undefined || subscription === undefined) {
    return (
      <div className="flex justify-center p-8">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (currentUser === null) {
    return <div>Please log in to manage billing.</div>;
  }

  if (!workspaceId) {
    return <div>No workspace found. Please create a workspace first.</div>;
  }

  const handleUpgrade = async (plan: "pro" | "enterprise") => {
    setIsCheckoutLoading(plan);
    try {
      const { url } = await createCheckout({
        userId: currentUser._id,
        workspaceId,
        plan: plan === "enterprise" ? "business" : plan,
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
      const { url } = await createPortal({ userId: currentUser._id });
      window.location.href = url;
    } catch (error) {
      toast.error("Failed to open billing portal: " + (error as Error).message);
      setIsCheckoutLoading(null);
    }
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Billing & Plans</h2>
          <p className="text-muted-foreground">Manage your subscription and view usage.</p>
        </div>
        <div className="flex items-center gap-4">
          <Badge variant={subscription.plan === "free" ? "secondary" : "default"}>
            {subscription.planName} Plan
          </Badge>
          {subscription.isPaid ? (
            <Button
              variant="outline"
              onClick={handleManageSubscription}
              disabled={!!isCheckoutLoading}
            >
              {isCheckoutLoading === "portal" && (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              )}
              Manage Subscription
            </Button>
          ) : null}
        </div>
      </div>

      <Tabs defaultValue="plans" className="space-y-4">
        <TabsList>
          <TabsTrigger value="plans">Available Plans</TabsTrigger>
          <TabsTrigger value="usage">Usage History</TabsTrigger>
        </TabsList>

        <TabsContent value="plans" className="space-y-4">
          <div className="grid gap-6 lg:grid-cols-3">
            <Card className={subscription.plan === "free" ? "border-primary shadow-md" : ""}>
              <CardHeader>
                <CardTitle>Free</CardTitle>
                <CardDescription>Perfect for trying out SAGE</CardDescription>
                <div className="mt-4 text-3xl font-bold">
                  $0<span className="text-sm font-normal text-muted-foreground">/mo</span>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <PlanFeature text="10 documents" />
                <PlanFeature text="100 queries/month" />
                <PlanFeature text="100 MB storage" />
                <PlanFeature text="Basic RAG queries" />
              </CardContent>
              <CardFooter>
                <Button className="w-full" variant="secondary" disabled>
                  Current Plan
                </Button>
              </CardFooter>
            </Card>

            <Card className={subscription.plan === "pro" ? "border-primary shadow-md" : ""}>
              <CardHeader>
                <div className="flex justify-between items-center">
                  <CardTitle>Pro</CardTitle>
                  {subscription.plan === "pro" && <Badge>Current</Badge>}
                </div>
                <CardDescription>For professionals and small teams</CardDescription>
                <div className="mt-4 text-3xl font-bold">
                  $29<span className="text-sm font-normal text-muted-foreground">/mo</span>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <PlanFeature text="1,000 documents" />
                <PlanFeature text="10,000 queries/month" />
                <PlanFeature text="10 GB storage" />
                <PlanFeature text="Advanced RAG + Graph queries" />
                <PlanFeature text="API access" />
              </CardContent>
              <CardFooter>
                <Button
                  className="w-full"
                  disabled={subscription.plan === "pro" || isCheckoutLoading === "pro"}
                  onClick={() => handleUpgrade("pro")}
                >
                  {isCheckoutLoading === "pro" && (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  )}
                  {subscription.plan === "pro" ? "Current Plan" : "Upgrade to Pro"}
                </Button>
              </CardFooter>
            </Card>

            <Card
              className={subscription.plan === "enterprise" ? "border-primary shadow-md" : ""}
            >
              <CardHeader>
                <div className="flex justify-between items-center">
                  <CardTitle>Enterprise</CardTitle>
                  {subscription.plan === "enterprise" && <Badge>Current</Badge>}
                </div>
                <CardDescription>For growing teams</CardDescription>
                <div className="mt-4 text-3xl font-bold">
                  $99<span className="text-sm font-normal text-muted-foreground">/mo</span>
                </div>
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
                  disabled={
                    subscription.plan === "enterprise" || isCheckoutLoading === "enterprise"
                  }
                  onClick={() => handleUpgrade("enterprise")}
                >
                  {isCheckoutLoading === "enterprise" && (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  )}
                  {subscription.plan === "enterprise"
                    ? "Current Plan"
                    : "Upgrade to Enterprise"}
                </Button>
              </CardFooter>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="usage" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Usage History</CardTitle>
              <CardDescription>Daily document processing volume</CardDescription>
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
