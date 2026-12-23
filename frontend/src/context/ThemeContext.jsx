import React, { createContext, useContext, useEffect, useState } from "react";

const ThemeContext = createContext(null);

const getStoredTheme = () => {
  try {
    return typeof localStorage?.getItem === "function" && localStorage.getItem("hrms_theme") === "dark";
  } catch {
    return false;
  }
};

const setStoredTheme = (value) => {
  try {
    if (typeof localStorage?.setItem === "function") {
      localStorage.setItem("hrms_theme", value);
    }
  } catch {
    // Ignore storage errors in restricted environments
  }
};

export function ThemeProvider({ children }) {
  const [dark, setDark] = useState(getStoredTheme);

  useEffect(() => {
    const root = document.documentElement;
    if (dark) {
      root.classList.add("dark");
      setStoredTheme("dark");
    } else {
      root.classList.remove("dark");
      setStoredTheme("light");
    }
  }, [dark]);

  return (
    <ThemeContext.Provider value={{ dark, toggleTheme: () => setDark((d) => !d) }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  return useContext(ThemeContext);
}
