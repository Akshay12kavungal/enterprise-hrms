import React from "react";
import { Button } from "./Button";

export function TabBar({ tabs, activeTab, onChange, className = "" }) {
  return (
    <div className={`flex flex-wrap gap-1.5 ${className}`}>
      {tabs.map((tab) => (
        <Button
          key={tab.key}
          size="sm"
          variant={activeTab === tab.key ? "default" : "outline"}
          onClick={() => onChange(tab.key)}
        >
          {tab.label}
        </Button>
      ))}
    </div>
  );
}
