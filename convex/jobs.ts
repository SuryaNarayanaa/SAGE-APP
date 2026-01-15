import { v } from "convex/values";
import { mutation, query } from "./_generated/server";
import { Doc, Id } from "./_generated/dataModel";

/**
 * Create a new job
 */
export const createJob = mutation({
  args: {
    documentId: v.optional(v.id("documents")),
    jobType: v.string(),
    progress: v.optional(v.number()),
    result: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    const now = Date.now();

    const jobId = await ctx.db.insert("jobs", {
      documentId: args.documentId,
      jobType: args.jobType,
      status: "pending",
      progress: args.progress ?? 0,
      createdAt: now,
      updatedAt: now,
      result: args.result,
    });

    return jobId;
  },
});

/**
 * Update job status
 */
export const updateJobStatus = mutation({
  args: {
    jobId: v.id("jobs"),
    status: v.union(
      v.literal("pending"),
      v.literal("running"),
      v.literal("completed"),
      v.literal("failed")
    ),
    progress: v.optional(v.number()),
    error: v.optional(v.string()),
    result: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    const { jobId, ...updates } = args;

    await ctx.db.patch(jobId, {
      ...updates,
      updatedAt: Date.now(),
    });

    return jobId;
  },
});



export const updateProgress = mutation({
  args: {
    documentId: v.id("documents"),
    step: v.string(),
    progress: v.number(),
    message: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    // Find if there is an existing job for this document and step (jobType)
    const existingJobs = await ctx.db
      .query("jobs")
      .withIndex("by_document_and_type", (q) => 
        q.eq("documentId", args.documentId).eq("jobType", args.step)
      )
      .collect();
    
    // We might have multiple, pick the most recent running/pending one
    const activeJob = existingJobs.find(j => j.status === "running" || j.status === "pending");
    
    if (activeJob) {
      await ctx.db.patch(activeJob._id, {
        progress: args.progress,
        updatedAt: Date.now(),
        // If progress is 100, maybe mark as completed? 
        // Python client might handle completion separately, but let's be safe
        status: args.progress >= 100 ? "completed" : "running",
      });
      return activeJob._id;
    } else {
      // Create new job for this step
      const jobId = await ctx.db.insert("jobs", {
        documentId: args.documentId,
        jobType: args.step,
        status: args.progress >= 100 ? "completed" : "running",
        progress: args.progress,
        createdAt: Date.now(),
        updatedAt: Date.now(),
        result: { message: args.message },
      });
      return jobId;
    }
  }
});

/**
 * Update job progress
 */
export const updateJobProgress = mutation({
  args: {
    jobId: v.id("jobs"),
    progress: v.number(),
  },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.jobId, {
      progress: args.progress,
      updatedAt: Date.now(),
    });

    return args.jobId;
  },
});

/**
 * Mark job as completed
 */
export const completeJob = mutation({
  args: {
    jobId: v.id("jobs"),
    result: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.jobId, {
      status: "completed",
      progress: 100,
      result: args.result,
      updatedAt: Date.now(),
    });

    return args.jobId;
  },
});

/**
 * Mark job as failed
 */
export const failJob = mutation({
  args: {
    jobId: v.id("jobs"),
    error: v.string(),
  },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.jobId, {
      status: "failed",
      error: args.error,
      updatedAt: Date.now(),
    });

    return args.jobId;
  },
});

/**
 * Delete a job
 */
export const deleteJob = mutation({
  args: {
    jobId: v.id("jobs"),
  },
  handler: async (ctx, args) => {
    await ctx.db.delete(args.jobId);
    return { success: true };
  },
});

/**
 * Get all jobs for a document
 */
export const getDocumentJobs = query({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    const jobs = await ctx.db
      .query("jobs")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .order("desc")
      .collect();

    return jobs;
  },
});

/**
 * Get jobs by status
 */
export const getJobsByStatus = query({
  args: {
    status: v.union(
      v.literal("pending"),
      v.literal("running"),
      v.literal("completed"),
      v.literal("failed")
    ),
  },
  handler: async (ctx, args) => {
    const jobs = await ctx.db
      .query("jobs")
      .withIndex("by_status", (q) => q.eq("status", args.status))
      .order("desc")
      .collect();

    return jobs;
  },
});

/**
 * Get jobs by type
 */
export const getJobsByType = query({
  args: {
    jobType: v.string(),
  },
  handler: async (ctx, args) => {
    const jobs = await ctx.db
      .query("jobs")
      .withIndex("by_type", (q) => q.eq("jobType", args.jobType))
      .order("desc")
      .collect();

    return jobs;
  },
});

/**
 * Get a single job by ID
 */
export const getJob = query({
  args: {
    jobId: v.id("jobs"),
  },
  handler: async (ctx, args) => {
    const job = await ctx.db.get(args.jobId);
    return job;
  },
});

/**
 * Get job with document
 */
export const getJobWithDocument = query({
  args: {
    jobId: v.id("jobs"),
  },
  handler: async (ctx, args) => {
    const job = await ctx.db.get(args.jobId);

    if (!job) {
      return null;
    }

    let document = null;
    if (job.documentId) {
      document = await ctx.db.get(job.documentId);
    }

    return {
      job,
      document,
    };
  },
});

/**
 * Get document jobs by type
 */
export const getDocumentJobsByType = query({
  args: {
    documentId: v.id("documents"),
    jobType: v.string(),
  },
  handler: async (ctx, args) => {
    const jobs = await ctx.db
      .query("jobs")
      .withIndex("by_document_and_type", (q) =>
        q.eq("documentId", args.documentId).eq("jobType", args.jobType)
      )
      .order("desc")
      .collect();

    return jobs;
  },
});

/**
 * Get processing status for a document
 */
export const getDocumentProcessingStatus = query({
  args: {
    documentId: v.id("documents"),
  },
  handler: async (ctx, args) => {
    const document = await ctx.db.get(args.documentId);

    if (!document) {
      return null;
    }

    const jobs = await ctx.db
      .query("jobs")
      .withIndex("by_document", (q) => q.eq("documentId", args.documentId))
      .collect();

    const totalJobs = jobs.length;
    const completedJobs = jobs.filter((j) => j.status === "completed").length;
    const failedJobs = jobs.filter((j) => j.status === "failed").length;
    const runningJobs = jobs.filter((j) => j.status === "running").length;
    const pendingJobs = jobs.filter((j) => j.status === "pending").length;

    // Calculate overall progress
    const totalProgress =
      jobs.length > 0
        ? jobs.reduce((sum, job) => sum + (job.progress ?? 0), 0) / jobs.length
        : 0;

    return {
      document,
      totalJobs,
      completedJobs,
      failedJobs,
      runningJobs,
      pendingJobs,
      overallProgress: Math.round(totalProgress),
      jobs,
    };
  },
});

/**
 * Get active jobs (pending or running)
 */
export const getActiveJobs = query({
  args: {},
  handler: async (ctx) => {
    const allJobs = await ctx.db.query("jobs").order("desc").collect();

    const activeJobs = allJobs.filter(
      (job) => job.status === "pending" || job.status === "running"
    );

    return activeJobs;
  },
});

/**
 * Get recent jobs
 */
export const getRecentJobs = query({
  args: {
    limit: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const limit = args.limit ?? 50;

    const jobs = await ctx.db
      .query("jobs")
      .order("desc")
      .take(limit);

    return jobs;
  },
});

/**
 * Clean up old completed jobs
 */
export const cleanupOldJobs = mutation({
  args: {
    olderThanDays: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const days = args.olderThanDays ?? 7;
    const cutoffTime = Date.now() - days * 24 * 60 * 60 * 1000;

    const oldJobs = await ctx.db.query("jobs").collect();

    const jobsToDelete = oldJobs.filter(
      (job) =>
        job.status === "completed" &&
        job.updatedAt < cutoffTime
    );

    for (const job of jobsToDelete) {
      await ctx.db.delete(job._id);
    }

    return {
      deletedCount: jobsToDelete.length,
    };
  },
});
