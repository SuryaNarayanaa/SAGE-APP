import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import { MessageSquare, Mail, Phone, CheckCircle } from "lucide-react";

export function CustomerSupport() {
  const [submitted, setSubmitted] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitted(true);
  };

  if (submitted) {
    return (
      <div className="p-8 max-w-2xl mx-auto text-center py-20">
        <div className="w-16 h-16 bg-green-100 text-green-600 rounded-full flex items-center justify-center mx-auto mb-6">
          <CheckCircle className="w-8 h-8" />
        </div>
        <h2 className="text-2xl font-bold mb-4">Ticket Submitted!</h2>
        <p className="text-muted-foreground mb-8">
          We've received your request and will get back to you within 24 hours.
          Check your email for a confirmation and ticket number.
        </p>
        <Button onClick={() => setSubmitted(false)}>Submit Another Request</Button>
      </div>
    );
  }

  return (
    <div className="p-8 max-w-4xl mx-auto">
      <h1 className="text-3xl font-bold mb-2">Customer Support</h1>
      <p className="text-muted-foreground mb-12">We're here to help. Choose a channel or fill out the form below.</p>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-12">
        <SupportChannel 
          icon={MessageSquare} 
          title="Live Chat" 
          desc="Available 9am - 5pm EST"
          action="Start Chat"
        />
        <SupportChannel 
          icon={Mail} 
          title="Email Support" 
          desc="Response within 24 hours"
          action="support@sage.ai"
        />
        <SupportChannel 
          icon={Phone} 
          title="Phone Support" 
          desc="Enterprise Plans Only"
          action="+1 (555) 123-4567"
        />
      </div>

      <div className="bg-card border rounded-xl p-8 shadow-sm">
        <h2 className="text-xl font-bold mb-6">Submit a Request</h2>
        <form className="space-y-6" onSubmit={handleSubmit}>
          <div className="grid grid-cols-2 gap-6">
            <div className="space-y-2">
              <label className="text-sm font-medium">Name</label>
              <input required className="w-full p-2 rounded-md border bg-background" placeholder="John Doe" />
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Email</label>
              <input required type="email" className="w-full p-2 rounded-md border bg-background" placeholder="john@example.com" />
            </div>
          </div>
          
          <div className="space-y-2">
            <label className="text-sm font-medium">Subject</label>
            <input required className="w-full p-2 rounded-md border bg-background" placeholder="Brief description of the issue" />
          </div>
          
          <div className="space-y-2">
            <label className="text-sm font-medium">Message</label>
            <textarea required className="w-full p-2 rounded-md border bg-background h-32" placeholder="Tell us more about what you need help with..." />
          </div>
          
          <div className="pt-2">
            <Button type="submit" className="w-full md:w-auto">Submit Ticket</Button>
          </div>
        </form>
      </div>
    </div>
  );
}

function SupportChannel({ icon: Icon, title, desc, action }: any) {
  return (
    <div className="p-6 rounded-xl bg-muted/30 border border-transparent hover:border-primary/20 transition-all text-center">
      <div className="w-12 h-12 rounded-full bg-background border shadow-sm flex items-center justify-center mx-auto mb-4 text-primary">
        <Icon className="w-6 h-6" />
      </div>
      <h3 className="font-semibold mb-1">{title}</h3>
      <p className="text-xs text-muted-foreground mb-4 uppercase tracking-wide">{desc}</p>
      <div className="text-sm font-medium text-primary">{action}</div>
    </div>
  );
}
