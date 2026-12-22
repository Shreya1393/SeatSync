import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { authApi } from "../api/auth";
import { refreshSession, setAuthLostHandler } from "../api/client";
import type { User } from "../api/types";
import { tokenStore } from "./tokenStore";

type Status = "loading" | "authenticated" | "anonymous";

interface AuthValue {
  user: User | null;
  status: Status;
  login(email: string, password: string): Promise<void>;
  signup(email: string, password: string, fullName: string): Promise<void>;
  logout(): Promise<void>;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<Status>("loading");
  const queryClient = useQueryClient();

  useEffect(() => {
    setAuthLostHandler(() => {
      setUser(null);
      setStatus("anonymous");
      queryClient.clear();
    });
    return () => setAuthLostHandler(null);
  }, [queryClient]);

  // Restore the session on page load. refreshSession() is single-flight, so React
  // StrictMode's double effect does not burn the rotating refresh token twice.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      if (!tokenStore.getRefresh()) {
        if (!cancelled) setStatus("anonymous");
        return;
      }
      const ok = await refreshSession();
      if (!ok) {
        if (!cancelled) setStatus("anonymous");
        return;
      }
      try {
        const me = await authApi.me();
        if (!cancelled) {
          setUser(me);
          setStatus("authenticated");
        }
      } catch {
        if (!cancelled) setStatus("anonymous");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const pair = await authApi.login(email, password);
    tokenStore.set(pair.access_token, pair.refresh_token);
    const me = await authApi.me();
    setUser(me);
    setStatus("authenticated");
  }, []);

  const signup = useCallback(
    async (email: string, password: string, fullName: string) => {
      await authApi.signup(email, password, fullName);
      await login(email, password);
    },
    [login],
  );

  const logout = useCallback(async () => {
    const refresh = tokenStore.getRefresh();
    const access = tokenStore.getAccess();
    tokenStore.clear();
    setUser(null);
    setStatus("anonymous");
    queryClient.clear();
    if (refresh) {
      try {
        await authApi.logout(refresh, access);
      } catch {
        /* the local session is already gone; server-side revoke is best effort */
      }
    }
  }, [queryClient]);

  const value = useMemo(
    () => ({ user, status, login, signup, logout }),
    [user, status, login, signup, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
