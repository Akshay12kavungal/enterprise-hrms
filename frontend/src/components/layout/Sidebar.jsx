import React from "react";
import { NavLink, Link } from "react-router-dom";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { AvatarInitials } from "../ui";

export function Sidebar({ company, groups, collapsed, onToggleCollapse, onNavigate, user }) {
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center justify-between border-b border-slate-200/80 px-4 dark:border-slate-800">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-indigo-900 text-xs font-bold tracking-wider text-white shadow-sm shadow-indigo-900/20">
            {(company?.company_code || "AH").slice(0, 2)}
          </div>
          {!collapsed && (
            <div className="truncate">
              <p className="truncate text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100">
                {company?.company_name || "AcmeHR"}
              </p>
              <p className="text-[11px] font-medium text-slate-400">Enterprise HRMS</p>
            </div>
          )}
        </div>
        {onToggleCollapse && (
          <button
            onClick={onToggleCollapse}
            className="hidden rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700 lg:inline-flex dark:hover:bg-slate-800"
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        )}
      </div>

      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {groups.map((group, idx) => (
          <div key={group.title || idx}>
            {group.title && !collapsed && (
              <p className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-widest text-slate-400/90">
                {group.title}
              </p>
            )}
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      `group relative flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-[13px] font-medium transition-all ${
                        collapsed ? "justify-center" : ""
                      } ${
                        isActive
                          ? "bg-indigo-50 text-indigo-900 shadow-2xs ring-1 ring-indigo-200/70 dark:bg-indigo-950/70 dark:text-indigo-200 dark:ring-indigo-800/60"
                          : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100"
                      }`
                    }
                    title={collapsed ? item.label : undefined}
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && (
                          <span className="absolute top-1.5 bottom-1.5 left-0 w-0.5 rounded-r bg-indigo-700 dark:bg-indigo-400" />
                        )}
                        <Icon
                          className={`h-4 w-4 shrink-0 ${
                            isActive
                              ? "text-indigo-700 dark:text-indigo-300"
                              : "text-slate-400 group-hover:text-slate-600 dark:group-hover:text-slate-300"
                          }`}
                        />
                        {!collapsed && <span className="truncate">{item.label}</span>}
                      </>
                    )}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {!collapsed && (
        <div className="border-t border-slate-200/80 p-3 dark:border-slate-800">
          <Link
            to="/self-service"
            onClick={onNavigate}
            className="flex items-center gap-2.5 rounded-xl bg-slate-50 px-3 py-2 transition-colors hover:bg-indigo-50/70 dark:bg-slate-950 dark:hover:bg-indigo-950/40"
          >
            <AvatarInitials name={user?.full_name} size="sm" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-slate-800 dark:text-slate-200">{user?.full_name}</p>
              <p className="truncate text-[10px] font-medium text-slate-400">
                {user?.employee_code || user?.role_codes?.[0]}
              </p>
            </div>
          </Link>
        </div>
      )}
    </div>
  );
}
