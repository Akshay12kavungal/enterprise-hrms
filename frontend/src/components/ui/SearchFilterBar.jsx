import React from "react";
import { Search } from "lucide-react";

export function SearchFilterBar({ searchValue, onSearchChange, placeholder = "Search...", children }) {
  return (
    <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 p-4 dark:border-slate-800">
      <div className="relative flex-1 min-w-[220px]">
        <Search className="absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
        <input
          value={searchValue}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder={placeholder}
          className="w-full rounded-lg border border-slate-200 bg-slate-50/60 py-2 pr-3 pl-9 text-sm focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-950"
        />
      </div>
      {children}
    </div>
  );
}
