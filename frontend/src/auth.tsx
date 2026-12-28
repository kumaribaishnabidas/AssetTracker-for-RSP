import { createContext, useCallback, useContext, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { api, clearSession, getStoredUser, getToken, setSession } from "./services/api";
import type { AuthUser } from "./types";

interface AuthContextValue {
  user: AuthUser | null;
  login: (username: string, password: string) => Promise<string>;
  verifyOtp: (challenge: string, code: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(() => (getToken() ? getStoredUser() : null));

  const login = useCallback(async (username: string, password: string) => {
    const result = await api.login(username, password);
    return result.challenge;
  }, []);

  const verifyOtp = useCallback(async (challenge: string, code: string) => {
    const session = await api.verifyLoginOtp(challenge, code);
    setSession(session);
    setUser(session);
  }, []);

  const logout = useCallback(() => {
    clearSession();
    setUser(null);
  }, []);

  const value = useMemo(() => ({ user, login, verifyOtp, logout }), [user, login, verifyOtp, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
