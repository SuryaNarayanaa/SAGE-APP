/**
 * Authentication Context for SAGE
 * Manages user state and provides auth-related hooks
 */

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";

// Mock types since we are bypassing Convex
type Id<_T> = string;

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
const USER_DATA_STORAGE_KEY = "sage_user_data";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [userId, setUserId] = useState<Id<"users"> | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  
  // Load persisted user ID on mount
  useEffect(() => {
    const storedUserId = localStorage.getItem(USER_ID_STORAGE_KEY);
    const storedUserData = localStorage.getItem(USER_DATA_STORAGE_KEY);
    
    if (storedUserId && storedUserData) {
      setUserId(storedUserId);
      setUser(JSON.parse(storedUserData));
    }
    setIsLoading(false);
  }, []);

  const login = useCallback(async (email: string, name: string) => {
    setIsLoading(true);
    try {
      // SIMULATED LOGIN
      const newUserId = "user_" + Math.random().toString(36).substr(2, 9);
      const newUser: User = {
        _id: newUserId,
        email,
        name,
        role: "user",
        workspaceId: "workspace_demo"
      };
      
      setUserId(newUserId);
      setUser(newUser);
      
      localStorage.setItem(USER_ID_STORAGE_KEY, newUserId);
      localStorage.setItem(USER_DATA_STORAGE_KEY, JSON.stringify(newUser));
      
      // Simulate API delay
      await new Promise(resolve => setTimeout(resolve, 500));
    } finally {
      setIsLoading(false);
    }
  }, []);

  const logout = useCallback(() => {
    setUserId(null);
    setUser(null);
    localStorage.removeItem(USER_ID_STORAGE_KEY);
    localStorage.removeItem(USER_DATA_STORAGE_KEY);
  }, []);

  const value: AuthContextType = {
    user,
    userId,
    isLoading,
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
