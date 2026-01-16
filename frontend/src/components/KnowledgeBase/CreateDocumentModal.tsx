"use client"

import { useState, useCallback } from "react"
import { useDropzone } from "react-dropzone"
import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"
import * as z from "zod"
import { Upload, FileText, Globe, Youtube, Image, Video, Music, X, Loader2, CheckCircle } from "lucide-react"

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
import { useAuth } from "@/providers/AuthProvider"
import { useFileUpload, useDocumentProcessing } from "@/hooks/useConvex"
import { useMutation } from "convex/react"
import { api } from "../../../../convex/_generated/api"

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
  onSuccess?: () => void
}

type UploadState = "idle" | "uploading" | "processing" | "success" | "error"

export function CreateDocumentModal({ children, open, onOpenChange, onSuccess }: CreateDocumentModalProps) {
  const [internalOpen, setInternalOpen] = useState(false)
  const isControlled = open !== undefined
  
  const isOpen = isControlled ? open : internalOpen
  const setIsOpen = isControlled ? onOpenChange! : setInternalOpen

  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [uploadState, setUploadState] = useState<UploadState>("idle")
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const { userId } = useAuth()
  const { uploadFile } = useFileUpload()
  const { processDocument } = useDocumentProcessing()
  const uploadDocument = useMutation(api.documents.uploadDocument)

  const form = useForm<z.infer<typeof formSchema>>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      filename: "",
      isPublic: false,
      tags: "",
    },
  })

  // File dropzone setup
  const onDrop = useCallback((acceptedFiles: File[]) => {
    if (acceptedFiles.length > 0) {
      const file = acceptedFiles[0]
      setSelectedFile(file)
      form.setValue("filename", file.name)
      
      // Auto-detect file type
      const ext = file.name.split(".").pop()?.toLowerCase() || ""
      const typeMap: Record<string, "pdf" | "image" | "audio" | "video"> = {
        pdf: "pdf",
        png: "image", jpg: "image", jpeg: "image", gif: "image", webp: "image",
        mp3: "audio", wav: "audio", m4a: "audio", ogg: "audio",
        mp4: "video", webm: "video", mov: "video", avi: "video",
      }
      if (typeMap[ext]) {
        form.setValue("fileType", typeMap[ext])
      }
    }
  }, [form])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    multiple: false,
    accept: {
      'application/pdf': ['.pdf'],
      'image/*': ['.png', '.jpg', '.jpeg', '.gif', '.webp'],
      'audio/*': ['.mp3', '.wav', '.m4a', '.ogg'],
      'video/*': ['.mp4', '.webm', '.mov', '.avi'],
    }
  })

  const handleClose = () => {
    setIsOpen(false)
    setSelectedFile(null)
    setUploadState("idle")
    setErrorMessage(null)
    form.reset()
  }

  async function onSubmit(values: z.infer<typeof formSchema>) {
    if (!userId) {
      setErrorMessage("You must be logged in to upload documents")
      return
    }

    setUploadState("uploading")
    setErrorMessage(null)

    try {
      // Handle URL-based sources (web, youtube)
      if (values.fileType === "web" || values.fileType === "youtube") {
        if (!values.url) {
          throw new Error("URL is required for web and YouTube sources")
        }

        // Create document record for URL
        const documentId = await uploadDocument({
          filename: values.url,
          fileType: values.fileType,
          userId,
          isPublic: values.isPublic,
          tags: values.tags ? values.tags.split(",").map(t => t.trim()) : undefined,
          metadata: {
            size: 0,
            url: values.url,
          },
        })

        setUploadState("processing")

        // Trigger processing
        try {
          await processDocument(documentId, "full")
        } catch (e) {
          console.warn("Processing trigger failed (AI service may be offline):", e)
        }

        setUploadState("success")
        setTimeout(() => {
          handleClose()
          onSuccess?.()
        }, 1500)
        return
      }

      // Handle file upload
      if (!selectedFile) {
        throw new Error("Please select a file to upload")
      }

      // Upload file to Convex storage
      const { documentId } = await uploadFile(selectedFile, userId)

      setUploadState("processing")

      // Trigger AI processing
      try {
        await processDocument(documentId, "full")
      } catch (e) {
        console.warn("Processing trigger failed (AI service may be offline):", e)
        // Document is still uploaded, just not processed yet
      }

      setUploadState("success")
      setTimeout(() => {
        handleClose()
        onSuccess?.()
      }, 1500)

    } catch (error) {
      console.error("Upload failed:", error)
      setUploadState("error")
      setErrorMessage(error instanceof Error ? error.message : "Upload failed")
    }
  }

  const fileType = form.watch("fileType")
  const isUrlType = fileType === "web" || fileType === "youtube"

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

            {isUrlType ? (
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
              <>
                {/* File Dropzone */}
                <div
                  {...getRootProps()}
                  className={`
                    border-2 border-dashed rounded-lg p-6 text-center cursor-pointer transition-colors
                    ${isDragActive ? "border-primary bg-primary/5" : "border-border hover:border-primary/50"}
                    ${selectedFile ? "bg-muted/30" : ""}
                  `}
                >
                  <input {...getInputProps()} />
                  {selectedFile ? (
                    <div className="flex items-center justify-center gap-3">
                      <FileText className="w-8 h-8 text-primary" />
                      <div className="text-left">
                        <p className="font-medium text-sm">{selectedFile.name}</p>
                        <p className="text-xs text-muted-foreground">
                          {(selectedFile.size / 1024 / 1024).toFixed(2)} MB
                        </p>
                      </div>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="ml-2"
                        onClick={(e) => {
                          e.stopPropagation()
                          setSelectedFile(null)
                          form.setValue("filename", "")
                        }}
                      >
                        <X className="w-4 h-4" />
                      </Button>
                    </div>
                  ) : (
                    <div>
                      <Upload className="w-8 h-8 mx-auto mb-2 text-muted-foreground" />
                      <p className="text-sm text-muted-foreground">
                        {isDragActive ? "Drop the file here" : "Drag & drop a file, or click to select"}
                      </p>
                      <p className="text-xs text-muted-foreground/60 mt-1">
                        PDF, Images, Audio, Video (max 100MB)
                      </p>
                    </div>
                  )}
                </div>

                <FormField
                  control={form.control}
                  name="filename"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Filename</FormLabel>
                      <FormControl>
                        <Input placeholder="e.g. Q4 Report.pdf" {...field} />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
              </>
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

            {errorMessage && (
              <div className="bg-destructive/10 border border-destructive/20 rounded-lg p-3 text-sm text-destructive">
                {errorMessage}
              </div>
            )}

            <DialogFooter>
              <Button 
                type="button" 
                variant="outline" 
                onClick={handleClose}
                disabled={uploadState === "uploading" || uploadState === "processing"}
              >
                Cancel
              </Button>
              <Button 
                type="submit" 
                disabled={uploadState !== "idle" && uploadState !== "error"}
              >
                {uploadState === "uploading" && (
                  <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Uploading...</>
                )}
                {uploadState === "processing" && (
                  <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Processing...</>
                )}
                {uploadState === "success" && (
                  <><CheckCircle className="mr-2 h-4 w-4" /> Done!</>
                )}
                {(uploadState === "idle" || uploadState === "error") && (
                  <>{isUrlType ? "Add Link" : "Upload File"}</>
                )}
              </Button>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
