import { useCallback, useEffect, useState } from "react";
import { API_URL } from "../api/report";
import { AuthContext } from "./useAuth";

const TOKEN_KEY = "bugsniff_token";

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY) || "");
  const [user, setUser] = useState(null);
  const [usage, setUsage] = useState(null);
  const [loading, setLoading] = useState(() => Boolean(localStorage.getItem(TOKEN_KEY)));

  const applySession = useCallback((nextToken, nextUser, nextUsage = null) => {
    if (nextToken) {
      localStorage.setItem(TOKEN_KEY, nextToken);
      setToken(nextToken);
    }
    setUser(nextUser || null);
    if (nextUsage !== undefined) {
      setUsage(nextUsage);
    }
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setToken("");
    setUser(null);
    setUsage(null);
  }, []);

  const refreshSession = useCallback(async (overrideToken) => {
    const activeToken = overrideToken ?? localStorage.getItem(TOKEN_KEY);
    if (!activeToken) {
      setUser(null);
      setUsage(null);
      setLoading(false);
      return null;
    }
    try {
      const res = await fetch(`${API_URL}/auth/me`, {
        headers: { Authorization: `Bearer ${activeToken}` },
      });
      if (!res.ok) {
        logout();
        return null;
      }
      const data = await res.json();
      setUser(data.user || null);
      setUsage(data.usage || null);
      return data;
    } catch {
      return null;
    } finally {
      setLoading(false);
    }
  }, [logout]);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch(`${API_URL}/auth/me`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!res.ok) {
          if (!cancelled) logout();
          return;
        }
        const data = await res.json();
        if (!cancelled) {
          setUser(data.user || null);
          setUsage(data.usage || null);
        }
      } catch {
        // Keep existing state on transient network error
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token, logout]);

  const login = async (email, password) => {
    const res = await fetch(`${API_URL}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) {
      throw new Error(data.message || "Sign in failed.");
    }
    applySession(data.token, data.user, null);
    await refreshSession(data.token);
    return data.user;
  };

  const register = async (email, password, name = "") => {
    const res = await fetch(`${API_URL}/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password, name }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) {
      throw new Error(data.message || "Registration failed.");
    }
    applySession(data.token, data.user, null);
    await refreshSession(data.token);
    return data.user;
  };

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        usage,
        loading,
        login,
        register,
        logout,
        refreshSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
