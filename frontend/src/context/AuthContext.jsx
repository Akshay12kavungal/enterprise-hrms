import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "../lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadMe = async () => {
    const token = localStorage.getItem("hrms_access_token");
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const { data } = await api.get("/auth/me/");
      setUser(data);
    } catch {
      localStorage.removeItem("hrms_access_token");
      localStorage.removeItem("hrms_refresh_token");
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMe();
  }, []);

  const login = async (email, password) => {
    const { data } = await api.post("/auth/login/", { email, password });
    localStorage.setItem("hrms_access_token", data.access);
    localStorage.setItem("hrms_refresh_token", data.refresh);
    setUser(data.user);
    return data.user;
  };

  const logout = async () => {
    const refresh = localStorage.getItem("hrms_refresh_token");
    try {
      if (refresh) await api.post("/auth/logout/", { refresh });
    } catch {
      // ignore network error during logout
    }
    localStorage.removeItem("hrms_access_token");
    localStorage.removeItem("hrms_refresh_token");
    setUser(null);
  };

  const hasRole = (...roles) => {
    if (!user?.role_codes) return false;
    if (user.role_codes.includes("SUPER_ADMIN")) return true;
    return roles.some((r) => user.role_codes.includes(r));
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, hasRole, refreshUser: loadMe }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
