import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, getToken, setToken } from "./api";
import type { AuthResponse, LoginResult, TwoFactorChallenge, User } from "./types";
import { isTwoFactorChallenge } from "./types";

interface AuthState {
  user: User | null;
  ready: boolean;
  login: (email: string, password: string) => Promise<TwoFactorChallenge | null>;
  completeTwoFactor: (challengeToken: string, code: string) => Promise<void>;
  register: (payload: Record<string, unknown>) => Promise<void>;
  logout: () => void;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  async function refresh() {
    if (!getToken()) {
      setUser(null);
      return;
    }
    const me = await api<User>("/api/auth/me");
    setUser(me);
  }

  useEffect(() => {
    refresh()
      .catch(() => setToken(null))
      .finally(() => setReady(true));
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      user,
      ready,
      async login(email, password) {
        const result = await api<LoginResult>("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
        if (isTwoFactorChallenge(result)) return result;
        setToken(result.access_token);
        setUser(result.user);
        return null;
      },
      async completeTwoFactor(challengeToken, code) {
        const result = await api<AuthResponse>("/api/auth/login/2fa", {
          method: "POST",
          body: JSON.stringify({ challenge_token: challengeToken, code }),
        });
        setToken(result.access_token);
        setUser(result.user);
      },
      async register(payload) {
        const result = await api<AuthResponse>("/api/auth/register", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        setToken(result.access_token);
        setUser(result.user);
      },
      logout() {
        setToken(null);
        setUser(null);
      },
      refresh,
    }),
    [user, ready],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("AuthProvider missing");
  return ctx;
}
