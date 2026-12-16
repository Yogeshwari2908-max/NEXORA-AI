import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        vault: {
          bg: "#070b14",
          surface: "#0d1322",
          elevated: "#131c31",
          border: "#1f2a44",
          violet: "#7c5cff",
          electric: "#38bdf8",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        glow: "0 0 30px -8px rgba(124, 92, 255, 0.35)",
      },
    },
  },
  plugins: [],
};

export default config;
