import React from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  BarChart3,
  BookOpen,
  Download,
  Home,
  PlusCircle,
  RefreshCw,
  Settings,
  Users,
  Wifi,
  WifiOff,
} from "lucide-react";
import { useApp } from "../context/AppContext";

export const Layout: React.FC = () => {
  const { business, isOnline, pendingSyncCount, isSyncing, syncNow, canInstallPWA, installPWA, t } =
    useApp();

  const navItems = [
    { to: "/", icon: Home, label: t("dashboard") },
    { to: "/contacts", icon: Users, label: t("contacts") },
    { to: "/add", icon: PlusCircle, label: t("addTransaction"), accent: true },
    { to: "/daily-khata", icon: BookOpen, label: t("dailyKhata") },
    { to: "/reports", icon: BarChart3, label: t("reports") },
  ];

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-slate-50 dark:bg-slate-950">
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex md:w-64 md:flex-col md:fixed md:inset-y-0 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800">
        <div className="p-5 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-blue-700 text-white flex items-center justify-center font-bold text-lg">
              ₹
            </div>
            <div className="min-w-0">
              <h1 className="font-bold text-slate-900 dark:text-white truncate">{t("appName")}</h1>
              <p className="text-xs text-slate-500 dark:text-slate-400 truncate">
                {business?.name || t("tagline")}
              </p>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition ${
                  isActive
                    ? "bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300"
                    : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                }`
              }
            >
              <item.icon className="w-5 h-5 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-slate-800 space-y-1">
          <NavLink
            to="/settings"
            className={({ isActive }) =>
              `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition ${
                isActive
                  ? "bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300"
                  : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              }`
            }
          >
            <Settings className="w-5 h-5 shrink-0" />
            <span>{t("settings")}</span>
          </NavLink>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 md:pl-64 flex flex-col min-h-screen pb-20 md:pb-6">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 bg-white/95 dark:bg-slate-900/95 backdrop-blur border-b border-slate-200 dark:border-slate-800 px-4 py-3 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0 md:hidden">
            <div className="w-8 h-8 rounded-lg bg-blue-700 text-white flex items-center justify-center font-bold">
              ₹
            </div>
            <div className="min-w-0">
              <div className="font-bold text-sm text-slate-900 dark:text-white truncate">
                {business?.name || t("appName")}
              </div>
            </div>
          </div>
          <div className="hidden md:block text-sm font-medium text-slate-600 dark:text-slate-300">
            {business?.name}
          </div>

          <div className="flex items-center gap-2">
            {canInstallPWA && (
              <button
                onClick={installPWA}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300 text-xs font-semibold"
              >
                <Download className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">{t("installApp")}</span>
              </button>
            )}

            {pendingSyncCount > 0 && (
              <button
                onClick={syncNow}
                disabled={!isOnline || isSyncing}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-amber-500 text-white text-xs font-semibold disabled:opacity-60"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isSyncing ? "animate-spin" : ""}`} />
                <span>
                  {pendingSyncCount} {t("syncPending")}
                </span>
              </button>
            )}

            <span
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium ${
                isOnline
                  ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                  : "bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
              }`}
            >
              {isOnline ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
              <span className="hidden sm:inline">{isOnline ? t("online") : t("offline")}</span>
            </span>

            <NavLink
              to="/settings"
              className="md:hidden p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label={t("settings")}
            >
              <Settings className="w-5 h-5" />
            </NavLink>
          </div>
        </header>

        <main className="flex-1 p-4 md:p-6 max-w-6xl w-full mx-auto">
          <Outlet />
        </main>
      </div>

      {/* Mobile Bottom Navigation (5 primary tabs) */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 z-30 bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 grid grid-cols-5 h-16">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === "/"}
            className={({ isActive }) =>
              `flex flex-col items-center justify-center gap-0.5 text-[11px] font-medium ${
                item.accent
                  ? "text-blue-700 dark:text-blue-400"
                  : isActive
                  ? "text-blue-700 dark:text-blue-400"
                  : "text-slate-500 dark:text-slate-400"
              }`
            }
          >
            <item.icon className={item.accent ? "w-6 h-6" : "w-5 h-5"} />
            <span className="truncate max-w-full px-1">{item.label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
};
