import React, { useMemo, useState } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Home, X } from "lucide-react";
import { NAV_GROUPS } from "../../config/navigation";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import { api } from "../../lib/api";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { AIChatWidget } from "../../features/ai/AIChatWidget";

export function AppLayout() {
  const { user, logout, hasRole } = useAuth();
  const { dark, toggleTheme } = useTheme();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  const { data: notifData, refetch: refetchNotifs } = useQuery({
    queryKey: ["notifications-top"],
    queryFn: async () => (await api.get("/notifications/?page_size=6")).data,
    enabled: !!user,
  });

  const { data: company } = useQuery({
    queryKey: ["company-settings"],
    queryFn: async () => (await api.get("/organization/settings/")).data,
    enabled: !!user,
  });

  const visibleGroups = useMemo(() => {
    return NAV_GROUPS.map((g) => ({
      ...g,
      items: g.items.filter((item) => !item.roles || hasRole(...item.roles)),
    })).filter((g) => g.items.length > 0);
  }, [user]);

  const breadcrumbs = useMemo(() => {
    const parts = location.pathname.split("/").filter(Boolean);
    if (parts.length === 0) return ["Dashboard"];
    return parts.map((p) => p.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()));
  }, [location.pathname]);

  const handleMarkAllRead = async () => {
    await api.post("/notifications/mark-all-read/");
    refetchNotifs();
  };

  return (
    <div className="flex min-h-screen bg-slate-50/80 dark:bg-slate-950">
      <aside
        className={`hidden shrink-0 border-r border-slate-200/90 bg-white transition-all duration-200 lg:block dark:border-slate-800 dark:bg-slate-900 ${
          collapsed ? "w-16" : "w-64"
        }`}
      >
        <div className="sticky top-0 h-screen">
          <Sidebar
            company={company}
            groups={visibleGroups}
            collapsed={collapsed}
            onToggleCollapse={() => setCollapsed((c) => !c)}
            user={user}
          />
        </div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-950/50 backdrop-blur-xs" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 w-64 bg-white shadow-xl dark:bg-slate-900">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute top-4 right-3 rounded-lg p-1 text-slate-500 hover:bg-slate-100"
            >
              <X className="h-5 w-5" />
            </button>
            <Sidebar
              company={company}
              groups={visibleGroups}
              collapsed={false}
              onNavigate={() => setMobileOpen(false)}
              user={user}
            />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar
          user={user}
          dark={dark}
          onToggleTheme={toggleTheme}
          onOpenMobileMenu={() => setMobileOpen(true)}
          notifications={notifData?.results || []}
          onMarkAllRead={handleMarkAllRead}
          onLogout={logout}
        />

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6 lg:px-8">
          {location.pathname !== "/" && (
            <div className="mb-4 flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
              <Link
                to="/"
                className="rounded p-0.5 text-slate-400 transition-colors hover:bg-slate-200/60 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                title="Dashboard"
              >
                <Home className="h-3.5 w-3.5" />
              </Link>
              {breadcrumbs.map((b, i) => (
                <React.Fragment key={i}>
                  <span className="text-slate-300 dark:text-slate-700">/</span>
                  <span className={i === breadcrumbs.length - 1 ? "font-medium text-slate-800 dark:text-slate-200" : ""}>
                    {b}
                  </span>
                </React.Fragment>
              ))}
            </div>
          )}
          <div key={location.pathname} className="animate-page-in">
            <Outlet />
          </div>
        </main>
      </div>
      <AIChatWidget />
    </div>
  );
}
