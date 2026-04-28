import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        omarai: {
          bg: "#0a0a0a",
          card: "#111111",
          border: "#1f1f1f",
          primary: "#ffffff",
          secondary: "#9ca3af",
          accent: "#3b82f6",
          high: "#ef4444",
          medium: "#f59e0b",
          low: "#22c55e",
        },
      },
    },
  },
  plugins: [],
};

export default config;
