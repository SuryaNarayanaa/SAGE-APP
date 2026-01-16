/* eslint-disable */
/**
 * Generated `api` utility.
 *
 * THIS CODE IS AUTOMATICALLY GENERATED.
 *
 * To regenerate, run `npx convex dev`.
 * @module
 */

import type * as actionCache from "../actionCache.js";
import type * as actions from "../actions.js";
import type * as admin from "../admin.js";
import type * as advanced from "../advanced.js";
import type * as agent from "../agent.js";
import type * as analytics from "../analytics.js";
import type * as chunks from "../chunks.js";
import type * as citations from "../citations.js";
import type * as documents from "../documents.js";
import type * as entities from "../entities.js";
import type * as helpers from "../helpers.js";
import type * as http from "../http.js";
import type * as internal_ from "../internal.js";
import type * as jobs from "../jobs.js";
import type * as queries from "../queries.js";
import type * as rateLimits from "../rateLimits.js";
import type * as search from "../search.js";
import type * as storage from "../storage.js";
import type * as users from "../users.js";
import type * as workflows from "../workflows.js";

import type {
  ApiFromModules,
  FilterApi,
  FunctionReference,
} from "convex/server";

declare const fullApi: ApiFromModules<{
  actionCache: typeof actionCache;
  actions: typeof actions;
  admin: typeof admin;
  advanced: typeof advanced;
  agent: typeof agent;
  analytics: typeof analytics;
  chunks: typeof chunks;
  citations: typeof citations;
  documents: typeof documents;
  entities: typeof entities;
  helpers: typeof helpers;
  http: typeof http;
  internal: typeof internal_;
  jobs: typeof jobs;
  queries: typeof queries;
  rateLimits: typeof rateLimits;
  search: typeof search;
  storage: typeof storage;
  users: typeof users;
  workflows: typeof workflows;
}>;

/**
 * A utility for referencing Convex functions in your app's public API.
 *
 * Usage:
 * ```js
 * const myFunctionReference = api.myModule.myFunction;
 * ```
 */
export declare const api: FilterApi<
  typeof fullApi,
  FunctionReference<any, "public">
>;

/**
 * A utility for referencing Convex functions in your app's internal API.
 *
 * Usage:
 * ```js
 * const myFunctionReference = internal.myModule.myFunction;
 * ```
 */
export declare const internal: FilterApi<
  typeof fullApi,
  FunctionReference<any, "internal">
>;

export declare const components: {};
