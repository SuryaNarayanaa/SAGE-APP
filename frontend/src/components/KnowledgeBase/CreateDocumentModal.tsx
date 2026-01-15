"use client"

import { useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"
import * as z from "zod"
import { Upload, FileText, Globe, Youtube, Image, Video, Music } from "lucide-react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"

const formSchema = z.object({
  filename: z.string().min(2, {
    message: "Filename must be at least 2 characters.",
  }),
  fileType: z.enum(["pdf", "image", "audio", "video", "web", "youtube"], {
    required_error: "Please select a file type.",
  }),
  url: z.string().url().optional().or(z.literal("")),
  isPublic: z.boolean().default(false),
  tags: z.string().optional(),
})

interface CreateDocumentModalProps {
  children?: React.ReactNode
  open?: boolean
  onOpenChange?: (open: boolean) => void
}

export function CreateDocumentModal({ children, open, onOpenChange }: CreateDocumentModalProps) {
  const [internalOpen, setInternalOpen] = useState(false)
  const isControlled = open !== undefined
  
  const isOpen = isControlled ? open : internalOpen
  const setIsOpen = isControlled ? onOpenChange! : setInternalOpen

  const form = useForm<z.infer<typeof formSchema>>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      filename: "",
      isPublic: false,
      tags: "",
    },
  })

  function onSubmit(values: z.infer<typeof formSchema>) {
    // This would normally call a Convex mutation
    console.log("Submitting:", values)
    
    // Simulate API call
    setTimeout(() => {
      setIsOpen(false)
      form.reset()
    }, 1000)
  }

  const fileType = form.watch("fileType")

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        {children}
      </DialogTrigger>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle>Add New Resource</DialogTitle>
          <DialogDescription>
            Upload a file or add a link to your Knowledge Base.
          </DialogDescription>
        </DialogHeader>
        
        <Form {...form}>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
            <FormField
              control={form.control}
              name="fileType"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Resource Type</FormLabel>
                  <Select onValueChange={field.onChange} defaultValue={field.value}>
                    <FormControl>
                      <SelectTrigger>
                        <SelectValue placeholder="Select type" />
                      </SelectTrigger>
                    </FormControl>
                    <SelectContent>
                      <SelectItem value="pdf"><div className="flex items-center gap-2"><FileText className="w-4 h-4" /> PDF Document</div></SelectItem>
                      <SelectItem value="image"><div className="flex items-center gap-2"><Image className="w-4 h-4" /> Image</div></SelectItem>
                      <SelectItem value="audio"><div className="flex items-center gap-2"><Music className="w-4 h-4" /> Audio</div></SelectItem>
                      <SelectItem value="video"><div className="flex items-center gap-2"><Video className="w-4 h-4" /> Video</div></SelectItem>
                      <SelectItem value="web"><div className="flex items-center gap-2"><Globe className="w-4 h-4" /> Web Page</div></SelectItem>
                      <SelectItem value="youtube"><div className="flex items-center gap-2"><Youtube className="w-4 h-4" /> YouTube Video</div></SelectItem>
                    </SelectContent>
                  </Select>
                  <FormMessage />
                </FormItem>
              )}
            />

            {(fileType === "web" || fileType === "youtube") ? (
              <FormField
                control={form.control}
                name="url"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>URL</FormLabel>
                    <FormControl>
                      <Input placeholder="https://..." {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
            ) : (
              <FormField
                control={form.control}
                name="filename"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Filename</FormLabel>
                    <FormControl>
                      <Input placeholder="e.g. Q4 Report.pdf" {...field} />
                    </FormControl>
                    <FormDescription>
                      {fileType ? "We'll upload this file to secure storage." : "Select a type first."}
                    </FormDescription>
                    <FormMessage />
                  </FormItem>
                )}
              />
            )}

            <FormField
              control={form.control}
              name="tags"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Tags</FormLabel>
                  <FormControl>
                    <Input placeholder="finance, q4, public" {...field} />
                  </FormControl>
                  <FormDescription>Comma separated tags</FormDescription>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="isPublic"
              render={({ field }) => (
                <FormItem className="flex flex-row items-center justify-between rounded-lg border p-3 shadow-sm">
                  <div className="space-y-0.5">
                    <FormLabel>Public Access</FormLabel>
                    <FormDescription>
                      Allow anyone with the link to view this resource
                    </FormDescription>
                  </div>
                  <FormControl>
                    <Switch
                      checked={field.value}
                      onCheckedChange={field.onChange}
                    />
                  </FormControl>
                </FormItem>
              )}
            />

            <DialogFooter>
              <Button type="submit" disabled={form.formState.isSubmitting}>
                {form.formState.isSubmitting && <Upload className="mr-2 h-4 w-4 animate-spin" />}
                {fileType === "web" || fileType === "youtube" ? "Add Link" : "Upload File"}
              </Button>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
