/**
 * Authentication Context for SAGE
 * Integrates with Convex Auth for user management
 */

import React, { createContext, useContext, useEffect, useState } from "react";
import { useConvexAuth, useQuery } from "convex/react";
import { api } from "../../../convex/_generated/api";
import type { Id } from "../../../convex/_generated/dataModel";

interface User {
  id: string;
  convexId: Id<"users">;
  email: string;
  name: string;
  avatarUrl?: string;
  role: "user" | "admin" | "owner";
  workspaceId?: string;
  createdAt?: number;
}

interface AuthContextType {
  user: User | null;
  userId: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const { isLoading: isConvexAuthLoading, isAuthenticated: isConvexAuthenticated } = useConvexAuth();
  const [user, setUser] = useState<User | null>(null);

  // Query current user data when authenticated
  const currentUser = useQuery(
    api.users.getCurrentUserByAuth,
    isConvexAuthenticated ? {} : "skip"
  );

  // Update user state when we get data from Convex
  useEffect(() => {
    if (currentUser) {
      setUser({
        id: currentUser._id,
        convexId: currentUser._id,
        email: currentUser.email || "",
        name: currentUser.name || "",
        avatarUrl: currentUser.avatarUrl || currentUser.image,
        role: currentUser.role || "user",
        workspaceId: currentUser.workspaceId,
        createdAt: currentUser.createdAt,
      });
    } else if (!isConvexAuthLoading && !isConvexAuthenticated) {
      setUser(null);
    }
  }, [currentUser, isConvexAuthLoading, isConvexAuthenticated]);

  const value: AuthContextType = {
    user,
    userId: user?.id ?? null,
    isLoading: isConvexAuthLoading || (isConvexAuthenticated && currentUser === undefined),
    isAuthenticated: isConvexAuthenticated && user !== null,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}

/**
 * Hook that ensures user is authenticated
 * Returns non-null user or throws
 */
export function useRequireAuth() {
  const { user, userId, isAuthenticated, isLoading } = useAuth();
  
  if (!isLoading && !isAuthenticated) {
    throw new Error("User must be authenticated");
  }
  
  return { user: user!, userId: userId!, isLoading };
}
