import type { AuthConfig } from "convex/server";

const siteUrl = process.env.CONVEX_SITE_URL;

if (!siteUrl) {
  throw new Error(
    "CONVEX_SITE_URL is not set. Configure it in the Convex dashboard to match your frontend URL.",
  );
}

export default {
  providers: [
    {
      domain: siteUrl,
      applicationID: "convex",
    },
  ],
} satisfies AuthConfig;
