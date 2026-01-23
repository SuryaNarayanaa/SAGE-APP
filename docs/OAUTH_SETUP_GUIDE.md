# OAuth Setup Guide for SAGE

This guide explains how to set up GitHub and Google OAuth authentication for SAGE.

## Overview

SAGE uses Convex Auth with OAuth providers (GitHub and Google) for user authentication. To use OAuth sign-in, you need to configure OAuth applications with these providers.

## Prerequisites

- Convex project created (https://dashboard.convex.dev)
- Your Convex deployment URL
- Your application's frontend URL (e.g., http://localhost:5173 for development)

## GitHub OAuth Setup

### 1. Create GitHub OAuth Application

1. Go to **GitHub Settings → Developer settings → OAuth Apps** (https://github.com/settings/developers)
2. Click **New OAuth App**
3. Fill in the application details:
   - **Application name**: `SAGE` (or your app name)
   - **Homepage URL**: `http://localhost:5173` (or your production URL)
   - **Authorization callback URL**: `https://standing-dolphin-25.convex.cloud/api/auth/github/callback`
     - For development: `https://standing-dolphin-25.convex.cloud/api/auth/github/callback`
     - Replace `standing-dolphin-25` with your actual deployment name
4. Click **Register application**
5. Copy the **Client ID** and **Client Secret**

### 2. Add GitHub Credentials to Convex

1. Go to your Convex dashboard (https://dashboard.convex.dev)
2. Navigate to **Settings → Environment Variables**
3. Add the following environment variables:
   - `GITHUB_ID`: Your GitHub OAuth App Client ID
   - `GITHUB_SECRET`: Your GitHub OAuth App Client Secret

## Google OAuth Setup

### 1. Create Google OAuth Application

1. Go to **Google Cloud Console** (https://console.cloud.google.com)
2. Create a new project (or select an existing one)
3. Enable the **Google+ API**:
   - Search for "Google+ API" in the search bar
   - Click on it and press **Enable**
4. Go to **Credentials** → **Create Credentials** → **OAuth 2.0 Client ID**
5. Select **Web application** as the application type
6. Add Authorized redirect URIs:
   - `https://your-convex-deployment.convex.cloud/api/auth/google/callback`
   - For development: `https://standing-dolphin-25.convex.cloud/api/auth/google/callback`
7. Click **Create**
8. Copy the **Client ID** and **Client Secret**

### 2. Add Google Credentials to Convex

1. Go to your Convex dashboard
2. Navigate to **Settings → Environment Variables**
3. Add the following environment variables:
   - `GOOGLE_ID`: Your Google OAuth Client ID
   - `GOOGLE_SECRET`: Your Google OAuth Client Secret

## Finding Your Convex Callback URL

Your Convex callback URL follows this pattern:
```
https://{DEPLOYMENT_NAME}.convex.cloud/api/auth/{PROVIDER}/callback
```

To find your deployment name:
1. Run `npx convex dev` and look for the deployment name in the output
2. Or check your `.env.local` file for `CONVEX_DEPLOYMENT`
3. Or visit https://dashboard.convex.dev and check your deployment

## Testing OAuth

1. Start your development server:
   ```bash
   npm run dev
   ```

2. Visit http://localhost:5173

3. Click on the GitHub or Google sign-in button

4. You should be redirected to the OAuth provider for authentication

5. After authentication, you should be redirected back to SAGE

## Troubleshootingbunx convex dev

### "Server Error" on Sign In

If you see `[CONVEX A(auth:signIn)] Server Error`:

1. **Check environment variables are set in Convex dashboard**:
   - Go to https://dashboard.convex.dev
   - Check Settings → Environment Variables
   - Verify `GITHUB_ID`, `GITHUB_SECRET`, `GOOGLE_ID`, `GOOGLE_SECRET` are all present

2. **Verify callback URLs**:
   - Ensure the redirect URIs in GitHub and Google match your Convex deployment URL
   - Callback URL format: `https://{deployment}.convex.cloud/api/auth/{provider}/callback`

3. **Check CONVEX_SITE_URL**:
   - Ensure `CONVEX_SITE_URL` environment variable is set in Convex
   - Should match your frontend deployment URL

4. **Clear browser cache and cookies**:
   - Try signing in from an incognito/private window

### Password Authentication Only

If you want to use only password authentication without OAuth:

1. Remove GitHub and Google from [convex/auth.ts](../../convex/auth.ts):
   ```typescript
   export const { auth, signIn, signOut, store, isAuthenticated } = convexAuth({
     providers: [
       CustomPassword,
       // Remove: GitHub,
       // Remove: Google,
     ],
   });
   ```

2. Push the changes to Convex:
   ```bash
   npx convex deploy
   ```

## Environment Variables Reference

### Local Development (.env.local)

No OAuth credentials needed in frontend `.env.local`. The frontend uses Convex client which communicates with your Convex backend.

### Convex Backend (Dashboard Settings)

Required OAuth environment variables in Convex dashboard:
- `GITHUB_ID`: GitHub OAuth Client ID
- `GITHUB_SECRET`: GitHub OAuth Client Secret
- `GOOGLE_ID`: Google OAuth Client ID
- `GOOGLE_SECRET`: Google OAuth Client Secret
- `CONVEX_SITE_URL`: Your frontend URL (e.g., http://localhost:5173 for dev)

## Production Deployment

For production:

1. Update callback URLs in GitHub and Google to your production domain
2. Update `CONVEX_SITE_URL` in Convex dashboard to your production frontend URL
3. Ensure HTTPS is used for all URLs
4. Test OAuth flow before going live

## Additional Resources

- [Convex Auth Documentation](https://docs.convex.dev/auth)
- [GitHub OAuth Documentation](https://docs.github.com/en/developers/apps/building-oauth-apps)
- [Google OAuth Documentation](https://developers.google.com/identity/protocols/oauth2)
- [Auth.js Documentation](https://authjs.dev/)
