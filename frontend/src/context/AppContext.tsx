"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { api, getStoredToken, setStoredToken } from "@/lib/api";
import type { User, UserPreferences } from "@/lib/types";

interface AppContextValue {
  user: User | null;
  preferences: UserPreferences | null;
  theme: "dark" | "light";
  loadingAuth: boolean;
  toggleTheme: () => void;
  setThemeMode: (mode: "dark" | "light") => void;
  login: (email: string, password: string) => Promise<void>;
  register: (
    email: string,
    fullName: string,
    password: string
  ) => Promise<void>;
  logout: () => void;
  refreshPreferences: () => Promise<void>;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [preferences, setPreferences] = useState<UserPreferences | null>(null);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [loadingAuth, setLoadingAuth] = useState(true);

  const applyThemeToDom = useCallback((mode: "dark" | "light") => {
    setTheme(mode);
    if (typeof document !== "undefined") {
      const root = document.documentElement;
      if (mode === "dark") {
        root.classList.add("dark");
      } else {
        root.classList.remove("dark");
      }
    }
    if (typeof window !== "undefined") {
      localStorage.setItem("videomind_theme", mode);
    }
  }, []);

  const refreshPreferences = useCallback(async () => {
    try {
      const prefs = await api.getPreferences();
      setPreferences(prefs);
      if (prefs.theme === "light" || prefs.theme === "dark") {
        applyThemeToDom(prefs.theme);
      }
    } catch {
      // Ignore if unauthenticated
    }
  }, [applyThemeToDom]);

  useEffect(() => {
    const savedTheme =
      typeof window !== "undefined"
        ? (localStorage.getItem("videomind_theme") as "dark" | "light" | null)
        : null;
    applyThemeToDom(savedTheme || "dark");

    const token = getStoredToken();
    if (!token) {
      setLoadingAuth(false);
      return;
    }

    api
      .me()
      .then(async (me) => {
        setUser(me);
        await refreshPreferences();
      })
      .catch(() => {
        setStoredToken(null);
        setUser(null);
      })
      .finally(() => {
        setLoadingAuth(false);
      });
  }, [applyThemeToDom, refreshPreferences]);

  const setThemeMode = useCallback(
    (mode: "dark" | "light") => {
      applyThemeToDom(mode);
      if (getStoredToken()) {
        api
          .updatePreferences({ theme: mode })
          .then(setPreferences)
          .catch(() => undefined);
      }
    },
    [applyThemeToDom]
  );

  const toggleTheme = useCallback(() => {
    setThemeMode(theme === "dark" ? "light" : "dark");
  }, [theme, setThemeMode]);

  const login = useCallback(
    async (email: string, password: string) => {
      const res = await api.login({ email, password });
      setStoredToken(res.access_token);
      setUser(res.user);
      await refreshPreferences();
    },
    [refreshPreferences]
  );

  const register = useCallback(
    async (email: string, fullName: string, password: string) => {
      const res = await api.register({ email, full_name: fullName, password });
      setStoredToken(res.access_token);
      setUser(res.user);
      await refreshPreferences();
    },
    [refreshPreferences]
  );

  const logout = useCallback(() => {
    setStoredToken(null);
    setUser(null);
    setPreferences(null);
  }, []);

  return (
    <AppContext.Provider
      value={{
        user,
        preferences,
        theme,
        loadingAuth,
        toggleTheme,
        setThemeMode,
        login,
        register,
        logout,
        refreshPreferences,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useApp must be used inside AppProvider");
  }
  return ctx;
}
