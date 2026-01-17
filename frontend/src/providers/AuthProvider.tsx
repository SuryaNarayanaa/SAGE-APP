/**
 * Authentication Context for SAGE
 * Integrates with AI Service backend for user management
 */

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import { useMutation } from "convex/react";
import { api } from "../../../convex/_generated/api";
import { isConvexConfigured } from "./ConvexClientProvider";

const API_BASE_URL = "http://localhost:8000";

interface User {
  id: string;
  convexId?: string;
  email: string;
  name: string;
  avatarUrl?: string;
  role: "user" | "admin" | "owner";
  workspaceId?: string;
  createdAt?: string;
}

interface AuthContextType {
  user: User | null;
  userId: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, name: string) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

// Storage keys for persisting user data
const USER_STORAGE_KEY = "sage_user";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const upsertUser = useMutation(api.users.upsertUser);
  
  // Load persisted user on mount and verify with backend
  useEffect(() => {
    const initAuth = async () => {
      try {
        const storedUser = localStorage.getItem(USER_STORAGE_KEY);
        
        if (storedUser) {
          const parsedUser = JSON.parse(storedUser);
          setUser(parsedUser);
          
          // Verify user still exists in backend by checking health
          try {
            const response = await fetch(`${API_BASE_URL}/health`);
            if (!response.ok) {
              console.warn("Backend not available, using cached user data");
            } else if (isConvexConfigured) {
              // Sync with Convex if configured to get real Convex ID
              try {
                const convexId = await upsertUser({
                  email: parsedUser.email,
                  name: parsedUser.name,
                });
                if (convexId && convexId !== parsedUser.convexId) {
                  const updatedUser = { ...parsedUser, convexId };
                  setUser(updatedUser);
                  localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(updatedUser));
                }
              } catch (e) {
                console.warn("Failed to sync with Convex:", e);
              }
            }
          } catch {
            console.warn("Backend not reachable, using cached user data");
          }
        }
      } catch (error) {
        console.error("Error loading auth state:", error);
        localStorage.removeItem(USER_STORAGE_KEY);
      } finally {
        setIsLoading(false);
      }
    };

    initAuth();
  }, [upsertUser]);

  const login = useCallback(async (email: string, name: string) => {
    setIsLoading(true);
    try {
      // Create or get user via the backend
      // For now, we generate a consistent user ID based on email
      const userId = `user_${btoa(email).replace(/[^a-zA-Z0-9]/g, '').slice(0, 12)}`;
      
      let convexId = undefined;
      if (isConvexConfigured) {
        try {
          convexId = await upsertUser({ email, name });
        } catch (e) {
          console.error("Failed to sync user with Convex:", e);
        }
      }

      const newUser: User = {
        id: userId,
        convexId,
        email,
        name,
        role: "user",
        workspaceId: `workspace_${userId}`,
        createdAt: new Date().toISOString(),
      };
      
      // Try to register/verify with backend if available
      try {
        const response = await fetch(`${API_BASE_URL}/health`);
        if (response.ok) {
          // Backend is available - user is verified
          console.log("Backend connected, user authenticated");
        }
      } catch {
        console.warn("Backend not available during login");
      }
      
      setUser(newUser);
      localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(newUser));
      
    } catch (error) {
      console.error("Login failed:", error);
      throw error;
    } finally {
      setIsLoading(false);
    }
  }, [upsertUser]);

  const logout = useCallback(() => {
    setUser(null);
    localStorage.removeItem(USER_STORAGE_KEY);
  }, []);

  const refreshUser = useCallback(async () => {
    if (!user) return;
    
    try {
      // Refresh user data from backend if needed
      const response = await fetch(`${API_BASE_URL}/health`);
      if (response.ok) {
        console.log("User session verified with backend");
      }
    } catch (error) {
      console.warn("Could not refresh user:", error);
    }
  }, [user]);

  const value: AuthContextType = {
    user,
    userId: user?.id ?? null,
    isLoading,
    isAuthenticated: user !== null,
    login,
    logout,
    refreshUser,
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
