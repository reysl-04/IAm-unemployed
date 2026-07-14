import { createContext, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { apiFetch, getAccessToken, setAccessToken, tryRefresh } from "../api";

type AuthState = {
  token: string | null;
  loading: boolean;
  login: (accessToken: string) => void;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  // The access token lives in memory (see api.ts); the refresh token is an
  // httpOnly cookie. On load we try a silent refresh to restore the session.
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      const ok = await tryRefresh();
      if (ok) setToken(getAccessToken());
      setLoading(false);
    })();
  }, []);

  function login(accessToken: string) {
    setAccessToken(accessToken);
    setToken(accessToken);
  }

  async function logout() {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // Ignore network errors on logout; local state is cleared regardless.
    }
    setAccessToken(null);
    setToken(null);
  }

  return (
    <AuthContext.Provider value={{ token, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
