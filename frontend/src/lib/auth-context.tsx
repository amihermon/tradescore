"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { API_BASE_URL, ApiError, TOKEN_STORAGE_KEY, getStoredToken } from "./api";
import { decodeJwt, isTokenExpired } from "./jwt";
import type { TokenResponse, UserRole } from "./types";

interface AuthState {
  token: string | null;
  role: UserRole | null;
  userId: string | null;
  loading: boolean; // true until we've checked localStorage on mount
}

interface AuthContextValue extends AuthState {
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AuthState>({ token: null, role: null, userId: null, loading: true });
  const router = useRouter();

  useEffect(() => {
    const token = getStoredToken();
    if (token) {
      const payload = decodeJwt(token);
      if (payload && !isTokenExpired(payload)) {
        setState({
          token,
          role: (payload.role as UserRole) ?? null,
          userId: (payload.sub as string) ?? null,
          loading: false,
        });
        return;
      }
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
    setState({ token: null, role: null, userId: null, loading: false });
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await fetch(`${API_BASE_URL}/auth/token`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
      let detail = "Login failed";
      try {
        const body = await res.json();
        detail = body.detail ?? detail;
      } catch {
        // ignore
      }
      throw new ApiError(detail, res.status);
    }
    const data: TokenResponse = await res.json();
    window.localStorage.setItem(TOKEN_STORAGE_KEY, data.access_token);
    const payload = decodeJwt(data.access_token);
    setState({
      token: data.access_token,
      role: (payload?.role as UserRole) ?? null,
      userId: (payload?.sub as string) ?? null,
      loading: false,
    });
  }, []);

  const logout = useCallback(() => {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    setState({ token: null, role: null, userId: null, loading: false });
    router.push("/login");
  }, [router]);

  const value = useMemo<AuthContextValue>(
    () => ({ ...state, login, logout, isAuthenticated: !!state.token }),
    [state, login, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
