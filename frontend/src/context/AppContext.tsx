import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiRequest, clearAuthSession, getActiveBusinessId, getAuthToken, setAuthSession } from "../api/client";
import { khataDb } from "../db/khataDb";
import { translations, type Language, type TranslationKey } from "../i18n/translations";

export interface BusinessInfo {
  id: string;
  name: string;
  business_type: string;
  currency: string;
  timezone: string;
  costing_method: string;
}

export interface UserInfo {
  id: string;
  email: string;
  full_name: string;
  phone?: string;
  preferred_language: Language;
  preferred_theme: "light" | "dark";
  memberships: Array<{
    id: string;
    business_id: string;
    role: string;
    is_default: boolean;
    business: BusinessInfo;
  }>;
}

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

interface AppContextValue {
  user: UserInfo | null;
  business: BusinessInfo | null;
  loadingAuth: boolean;
  lang: Language;
  theme: "light" | "dark";
  isOnline: boolean;
  pendingSyncCount: number;
  isSyncing: boolean;
  canInstallPWA: boolean;
  t: (key: TranslationKey) => string;
  loginSuccess: (token: string, businessId: string, user: UserInfo) => void;
  logout: () => void;
  setLanguage: (lang: Language) => Promise<void>;
  setTheme: (theme: "light" | "dark") => Promise<void>;
  syncNow: () => Promise<void>;
  refreshPendingCount: () => Promise<void>;
  installPWA: () => Promise<void>;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [loadingAuth, setLoadingAuth] = useState(true);
  const [lang, setLangState] = useState<Language>(
    (localStorage.getItem("khata_lang") as Language) || "en"
  );
  const [theme, setThemeState] = useState<"light" | "dark">(
    (localStorage.getItem("khata_theme") as "light" | "dark") || "light"
  );
  const [isOnline, setIsOnline] = useState<boolean>(navigator.onLine);
  const [pendingSyncCount, setPendingSyncCount] = useState<number>(0);
  const [isSyncing, setIsSyncing] = useState<boolean>(false);
  const [installPrompt, setInstallPrompt] = useState<BeforeInstallPromptEvent | null>(null);

  const activeBizId = getActiveBusinessId();
  const business =
    user?.memberships.find((m) => m.business_id === activeBizId)?.business ||
    user?.memberships[0]?.business ||
    null;

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    localStorage.setItem("khata_theme", theme);
  }, [theme]);

  useEffect(() => {
    localStorage.setItem("khata_lang", lang);
  }, [lang]);

  const refreshPendingCount = useCallback(async () => {
    const count = await khataDb.drafts
      .where("status")
      .anyOf(["pending_sync", "failed"])
      .count();
    setPendingSyncCount(count);
  }, []);

  const syncNow = useCallback(async () => {
    if (!navigator.onLine || !getAuthToken()) return;
    const pending = await khataDb.drafts
      .where("status")
      .anyOf(["pending_sync", "failed"])
      .toArray();
    if (pending.length === 0) return;

    setIsSyncing(true);
    try {
      const res = await apiRequest<{
        results: Array<{ idempotency_key: string; status: string; error?: string }>;
      }>("/sync/batch", {
        method: "POST",
        body: JSON.stringify({
          operations: pending.map((p) => ({
            idempotency_key: p.localId,
            operation_type: p.operationType,
            payload: p.payload,
          })),
        }),
      });

      for (const r of res.results) {
        const draft = pending.find((p) => p.localId === r.idempotency_key);
        if (draft?.id) {
          if (r.status === "synced") {
            await khataDb.drafts.update(draft.id, {
              status: "synced",
              updatedAt: new Date().toISOString(),
            });
          } else {
            await khataDb.drafts.update(draft.id, {
              status: "failed",
              errorMessage: r.error || "Sync failed",
              updatedAt: new Date().toISOString(),
            });
          }
        }
      }
    } catch {
      // keep pending for next retry
    } finally {
      setIsSyncing(false);
      await refreshPendingCount();
    }
  }, [refreshPendingCount]);

  useEffect(() => {
    const onOnline = () => {
      setIsOnline(true);
      void syncNow();
    };
    const onOffline = () => setIsOnline(false);
    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setInstallPrompt(e as BeforeInstallPromptEvent);
    };

    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    void refreshPendingCount();

    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
    };
  }, [syncNow, refreshPendingCount]);

  useEffect(() => {
    const token = getAuthToken();
    if (!token) {
      setLoadingAuth(false);
      return;
    }
    apiRequest<UserInfo>("/auth/me")
      .then((u) => {
        setUser(u);
        setLangState(u.preferred_language || "en");
        setThemeState(u.preferred_theme || "light");
        if (!getActiveBusinessId() && u.memberships[0]) {
          localStorage.setItem("khata_business_id", u.memberships[0].business_id);
        }
      })
      .catch(() => {
        clearAuthSession();
        setUser(null);
      })
      .finally(() => setLoadingAuth(false));
  }, []);

  const loginSuccess = (token: string, businessId: string, u: UserInfo) => {
    setAuthSession(token, businessId);
    setUser(u);
    setLangState(u.preferred_language || "en");
    setThemeState(u.preferred_theme || "light");
  };

  const logout = () => {
    clearAuthSession();
    setUser(null);
  };

  const setLanguage = async (newLang: Language) => {
    setLangState(newLang);
    if (getAuthToken()) {
      try {
        await apiRequest("/auth/preferences", {
          method: "PATCH",
          body: JSON.stringify({ preferred_language: newLang }),
        });
      } catch {
        // ignore offline
      }
    }
  };

  const setTheme = async (newTheme: "light" | "dark") => {
    setThemeState(newTheme);
    if (getAuthToken()) {
      try {
        await apiRequest("/auth/preferences", {
          method: "PATCH",
          body: JSON.stringify({ preferred_theme: newTheme }),
        });
      } catch {
        // ignore offline
      }
    }
  };

  const installPWA = async () => {
    if (!installPrompt) return;
    await installPrompt.prompt();
    const choice = await installPrompt.userChoice;
    if (choice.outcome === "accepted") {
      setInstallPrompt(null);
    }
  };

  const t = useCallback(
    (key: TranslationKey): string => {
      return translations[lang]?.[key] ?? translations.en[key] ?? key;
    },
    [lang]
  );

  return (
    <AppContext.Provider
      value={{
        user,
        business,
        loadingAuth,
        lang,
        theme,
        isOnline,
        pendingSyncCount,
        isSyncing,
        canInstallPWA: !!installPrompt,
        t,
        loginSuccess,
        logout,
        setLanguage,
        setTheme,
        syncNow,
        refreshPendingCount,
        installPWA,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used within AppProvider");
  return ctx;
}
