/**
 * Authentication Context for SAGE
 * Manages user state and provides auth-related hooks
 */

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import { useMutation, useQuery } from "convex/react";
import { api } from "../../../convex/_generated/api";
import type { Id } from "../../../convex/_generated/dataModel";

interface User {
  _id: Id<"users">;
  email: string;
  name: string;
  avatarUrl?: string;
  role: "user" | "admin" | "owner";
  workspaceId?: Id<"workspaces">;
}

interface AuthContextType {
  user: User | null;
  userId: Id<"users"> | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, name: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

// Storage key for persisting user ID
const USER_ID_STORAGE_KEY = "sage_user_id";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [userId, setUserId] = useState<Id<"users"> | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  
  const upsertUser = useMutation(api.users.upsertUser);
  
  // Query current user if we have an ID
  const user = useQuery(
    api.users.getCurrentUser,
    userId ? { userId } : "skip"
  );

  // Load persisted user ID on mount
  useEffect(() => {
    const storedUserId = localStorage.getItem(USER_ID_STORAGE_KEY);
    if (storedUserId) {
      setUserId(storedUserId as Id<"users">);
    }
    setIsLoading(false);
  }, []);

  const login = useCallback(async (email: string, name: string) => {
    setIsLoading(true);
    try {
      const newUserId = await upsertUser({ email, name });
      setUserId(newUserId);
      localStorage.setItem(USER_ID_STORAGE_KEY, newUserId);
    } finally {
      setIsLoading(false);
    }
  }, [upsertUser]);

  const logout = useCallback(() => {
    setUserId(null);
    localStorage.removeItem(USER_ID_STORAGE_KEY);
  }, []);

  const value: AuthContextType = {
    user: user as User | null,
    userId,
    isLoading: isLoading || (userId !== null && user === undefined),
    isAuthenticated: userId !== null && user !== null,
    login,
    logout,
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
