import { createContext, useContext, useEffect, useState } from "react";
import { api, setToken, subscribeServerStatus } from "../lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [serverState, setServerState] = useState("idle");

  useEffect(() => subscribeServerStatus(setServerState), []);

  useEffect(() => {
    const token = localStorage.getItem("documind_token");
    if (!token) {
      api.wakeBackend();
      setLoading(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch((err) => {
        if (err?.status === 401 || err?.status === 403) {
          setToken(null);
          setUser(null);
        }
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email, password) => {
    const res = await api.login({ email, password });
    setToken(res.access_token);
    setUser(res.user);
    return res.user;
  };

  const register = async (name, email, password, inviteCode) => {
    const payload = { name, email, password };
    if (inviteCode && inviteCode.trim()) {
      payload.invite_code = inviteCode.trim();
    }
    const res = await api.register(payload);
    setToken(res.access_token);
    setUser(res.user);
    return res.user;
  };

  const logout = () => {
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, serverState, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
