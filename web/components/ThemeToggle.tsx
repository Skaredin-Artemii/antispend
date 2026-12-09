"use client";

import { useTheme } from "@/lib/theme";

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={theme === "dark" ? "Включить светлую тему" : "Включить тёмную тему"}
      className="w-10 h-10 rounded-full bg-surface border border-line text-ink flex items-center justify-center hover:bg-line/40 transition"
    >
      {theme === "dark" ? "☀" : "☾"}
    </button>
  );
}