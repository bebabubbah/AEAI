"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, ApiError } from "./api";
import type { Me } from "./types";

interface AuthState {
  me: Me | null;
  loading: boolean;
  /** True right after the user deliberately signed out (guards then skip the ?next= return path). */
  signedOut: boolean;
  refresh: () => Promise<Me | null>;
  setMe: (me: Me | null) => void;
  login: (email: string, password: string) => Promise<Me>;
  register: (data: { email: string; password: string; display_name: string; accept_terms: boolean }) => Promise<Me>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [signedOut, setSignedOut] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const user = await api.get<Me>("/auth/me");
      setMe(user);
      return user;
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setMe(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    api
      .get<Me>("/auth/me")
      .then((user) => { if (!cancelled) setMe(user); })
      .catch(() => { if (!cancelled) setMe(null); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      me,
      loading,
      signedOut,
      refresh,
      setMe,
      login: async (email, password) => {
        const user = await api.post<Me>("/auth/login", { email, password });
        setSignedOut(false);
        setMe(user);
        return user;
      },
      register: async (data) => {
        const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
        const user = await api.post<Me>("/auth/register", { ...data, timezone });
        setSignedOut(false);
        setMe(user);
        return user;
      },
      logout: async () => {
        try {
          await api.post("/auth/logout");
        } finally {
          setSignedOut(true);
          setMe(null);
        }
      },
    }),
    [me, loading, signedOut, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

/** Like useAuth, but returns null outside an AuthProvider (useful for isolated components). */
export function useMaybeAuth(): AuthState | null {
  return useContext(AuthContext);
}
