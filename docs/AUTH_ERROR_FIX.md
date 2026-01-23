# SAGE Authentication: OAuth Configuration

## Status: ✅ GitHub OAuth Enabled

GitHub OAuth authentication has been successfully configured in your Convex backend.

## Configuration Summary

The system is now set up to support:
- ✅ **GitHub OAuth** - Configured and working
- ✅ **Password Authentication** - Available
- Optional: **Google OAuth** - Can be enabled by adding Google credentials to Convex

## Implementation Details

The authentication system is configured in [convex/auth.ts](../convex/auth.ts):

```typescript
export const { auth, signIn, signOut, store, isAuthenticated } = convexAuth({
  providers: [
    CustomPassword,  // Email/password authentication
    GitHub,          // ✅ GitHub OAuth - Working
    Google,          // Optional - add credentials to enable
  ],
});
```

**Frontend authentication** is handled in [frontend/src/components/Auth/index.tsx](../frontend/src/components/Auth/index.tsx) with:
- GitHub OAuth button with proper error handling
- Google OAuth button (ready when credentials are added)
- Email/password form with sign up and sign in flows

## How GitHub OAuth Works

1. User clicks **GitHub** button on auth page
2. Browser redirects to GitHub OAuth consent screen
3. User authorizes the application
4. GitHub redirects back to: `https://your-convex-deployment.convex.cloud/api/auth/github/callback`
5. Convex Auth creates/updates user in the database
6. User is signed in automatically

## Testing GitHub OAuth

1. Start the development server:
   ```bash
   npm run dev
   ```

2. Navigate to the sign-in page

3. Click the **GitHub** button

4. You should be redirected to GitHub's OAuth consent page

5. Authorize the application

6. You should be redirected back and signed in to SAGE

## Next Steps

### To Enable Google OAuth

Google OAuth is also configured but not yet enabled. To enable it:
1. Create a Google OAuth application (see [docs/OAUTH_SETUP_GUIDE.md](./OAUTH_SETUP_GUIDE.md))
2. Add `GOOGLE_ID` and `GOOGLE_SECRET` to your Convex dashboard (Settings → Environment Variables)
3. Google sign-in button will automatically become functional

### Troubleshooting GitHub Auth Issues

If you encounter any issues with GitHub OAuth:

1. **Verify credentials in Convex dashboard**:
   - Visit https://dashboard.convex.dev
   - Go to Settings → Environment Variables
   - Confirm `GITHUB_ID` and `GITHUB_SECRET` are correctly set

2. **Check GitHub OAuth app callback URL**:
   - In your GitHub OAuth app settings, the callback URL should be:
     ```
     https://{your-deployment}.convex.cloud/api/auth/github/callback
     ```
   - Verify this matches exactly

3. **Verify CONVEX_SITE_URL**:
   - This environment variable should be set in your Convex dashboard
   - It should match your frontend URL

4. **Restart development server**:
   - Stop and restart `npx convex dev` after updating environment variables

5. **Clear browser cache**:
   - Try signing in from an incognito/private window

## Related Files

- [convex/auth.ts](../convex/auth.ts) - Auth configuration
- [frontend/src/providers/AuthProvider.tsx](../frontend/src/providers/AuthProvider.tsx) - Frontend auth provider
- [docs/OAUTH_SETUP_GUIDE.md](./OAUTH_SETUP_GUIDE.md) - Detailed OAuth setup instructions

## Additional Resources

- [Convex Auth Documentation](https://docs.convex.dev/auth)
- [Auth.js OAuth Providers](https://authjs.dev/concepts/oauth-providers)
