import React, { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Clock,
  FileDown,
  FileSpreadsheet,
  LayoutDashboard,
  Menu,
  ShieldAlert,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { churnApi } from "../api/client";

const NAV_ITEMS = [
  { path: "/", label: "Overview", icon: LayoutDashboard },
  { path: "/analytics", label: "Customer Analytics", icon: BarChart3 },
  { path: "/customers", label: "Customer Management", icon: Users },
  { path: "/predict", label: "Churn Prediction", icon: Sparkles },
  { path: "/batch-predict", label: "Batch Prediction", icon: FileSpreadsheet },
  { path: "/model-performance", label: "Model Performance", icon: Activity },
  { path: "/history", label: "Prediction History", icon: Clock },
  { path: "/reports", label: "Reports", icon: FileDown },
];

export function Layout({ children }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const location = useLocation();

  useEffect(() => {
    setSidebarOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    let mounted = true;
    churnApi
      .health()
      .then((data) => mounted && setHealth(data))
      .catch(() => mounted && setHealth({ status: "offline" }));
    return () => {
      mounted = false;
    };
  }, []);

  const currentNav =
    NAV_ITEMS.find((n) => n.path === location.pathname) || NAV_ITEMS[0];

  const SidebarContent = (
    <div className="flex h-full flex-col bg-slate-900 text-slate-300">
      <div className="flex items-center justify-between px-5 py-5 border-b border-slate-800">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white shadow-lg shadow-brand-600/30">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <div>
            <p className="text-base font-bold tracking-tight text-white">ChurnGuard</p>
            <p className="text-[11px] font-medium text-slate-400">Retention Intelligence</p>
          </div>
        </div>
        <button
          onClick={() => setSidebarOpen(false)}
          className="lg:hidden rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
          aria-label="Close sidebar"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 px-3 py-4 overflow-y-auto">
        {NAV_ITEMS.map(({ path, label, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                isActive
                  ? "bg-brand-600 text-white shadow-sm"
                  : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span className="truncate">{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-slate-800 p-4">
        <div className="rounded-xl bg-slate-800/70 p-3">
          <div className="flex items-center gap-2">
            <span
              className={`h-2 w-2 rounded-full ${
                health?.status === "healthy"
                  ? "bg-emerald-400"
                  : health?.status === "degraded"
                  ? "bg-amber-400"
                  : "bg-rose-400"
              }`}
            />
            <span className="text-xs font-semibold text-white">
              {health?.status === "healthy"
                ? "API & ML Online"
                : health
                ? "Connection Issue"
                : "Connecting..."}
            </span>
          </div>
          {health?.best_model_name && (
            <p className="mt-1.5 text-[11px] text-slate-400 truncate">
              Model: <span className="text-slate-200">{health.best_model_name}</span>
            </p>
          )}
          {health?.database_dialect && (
            <p className="mt-0.5 text-[11px] text-slate-400 uppercase tracking-wide">
              DB: <span className="text-slate-200">{health.database_dialect}</span>
            </p>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-64 lg:flex-col z-30">
        {SidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="relative z-50 w-64 max-w-[80vw] h-full shadow-2xl">
            {SidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col lg:pl-64 min-w-0">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 sm:px-6 lg:px-8 backdrop-blur">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="text-lg font-bold tracking-tight text-slate-900 truncate">
                {currentNav.label}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {health?.customer_count > 0 && (
              <span className="hidden sm:inline-flex items-center rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
                {health.customer_count.toLocaleString()} customers
              </span>
            )}
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${
                health?.status === "healthy"
                  ? "bg-emerald-50 text-emerald-700"
                  : "bg-slate-100 text-slate-600"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  health?.status === "healthy" ? "bg-emerald-500" : "bg-amber-500"
                }`}
              />
              Live Data
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
