import { createContext, useContext } from "react";

export const AuthContext = createContext(null);

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}

export function getAuthHeaders() {
  const token = localStorage.getItem("bugsniff_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}
