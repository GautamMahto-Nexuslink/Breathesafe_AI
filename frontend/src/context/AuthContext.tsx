import * as React from "react";
import { api, setUnauthorizedHandler, tokenStore } from "@/services/api";
import type { User } from "@/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (name: string, email: string, password: string) => Promise<User>;
  logout: () => void;
  refresh: () => Promise<void>;
  setUser: (u: User) => void;
}

const AuthCtx = React.createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<User | null>(null);
  const [loading, setLoading] = React.useState(true);

  const logout = React.useCallback(() => {
    if (tokenStore.get()) api("/api/auth/logout", { method: "POST" }).catch(() => undefined);
    tokenStore.clear();
    setUser(null);
  }, []);

  const refresh = React.useCallback(async () => {
    if (!tokenStore.get()) { setLoading(false); return; }
    try { setUser(await api<User>("/api/auth/me")); } catch { tokenStore.clear(); setUser(null); } finally { setLoading(false); }
  }, []);

  React.useEffect(() => {
    setUnauthorizedHandler(() => { tokenStore.clear(); setUser(null); });
    refresh();
  }, [refresh]);

  const login = async (email: string, password: string) => {
    const r = await api<{ access_token: string; user: User }>("/api/auth/login", { method: "POST", body: { email, password } });
    tokenStore.set(r.access_token);
    setUser(r.user);
    return r.user;
  };
  const register = async (name: string, email: string, password: string) => {
    const r = await api<{ access_token: string; user: User }>("/api/auth/register", { method: "POST", body: { name, email, password } });
    tokenStore.set(r.access_token);
    setUser(r.user);
    return r.user;
  };

  return <AuthCtx.Provider value={{ user, loading, login, register, logout, refresh, setUser }}>{children}</AuthCtx.Provider>;
}

export function useAuth() {
  const ctx = React.useContext(AuthCtx);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
