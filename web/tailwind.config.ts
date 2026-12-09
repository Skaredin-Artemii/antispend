import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        bg: "#FAFAF7",
        surface: "#FFFFFF",
        ink: "#1C1B19",
        muted: "#6B6862",
        line: "#E8E5DE",
        primary: "#2F6B4F",
        accent: "#E8A13A",
        danger: "#B4543E",
        success: "#3E8E6A",
      },
      borderRadius: { xl: "16px", "2xl": "24px" },
      boxShadow: {
        card: "0 1px 2px rgba(0,0,0,0.04), 0 8px 24px rgba(0,0,0,0.06)",
      },
    },
  },
  plugins: [],
};

export default config;