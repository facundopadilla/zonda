/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Light theme — warm off-white, sun-bleached desert paper
        paper: "#FAF7F2",
        surface: "#FFFFFF",
        ink: "#241E19",
        "ink-soft": "#5B5148",
        "ink-muted": "#8A8074",
        line: "#E8E1D6",
        // Dark theme — near-black blue-gray dusk before the Zonda hits
        dusk: "#14171C",
        "dusk-surface": "#1C2028",
        "dusk-ink": "#EDE9E2",
        "dusk-ink-soft": "#B4AFA6",
        "dusk-ink-muted": "#726C63",
        "dusk-line": "#2C313B",
        // Single accent
        ember: "#F97316",
        "ember-dim": "#C2570D",
        // Semantic severity
        "sev-low": "#65A30D",
        "sev-medium": "#EAB308",
        "sev-high": "#F97316",
        "sev-critical": "#DC2626",
      },
      fontFamily: {
        display: ["'Barlow Condensed'", "system-ui", "sans-serif"],
        sans: [
          "'Public Sans'",
          "-apple-system",
          "BlinkMacSystemFont",
          "sans-serif",
        ],
      },
      boxShadow: {
        panel: "0 0 0 1px rgba(36,30,25,0.06), 0 2px 4px rgba(36,30,25,0.06), 0 8px 24px rgba(36,30,25,0.08)",
        "panel-dark": "0 0 0 1px rgba(255,255,255,0.08)",
        fab: "0 4px 10px rgba(249,115,22,0.35), 0 1px 2px rgba(0,0,0,0.15)",
      },
      animation: {
        "sheet-up": "sheet-up 240ms cubic-bezier(0.23,1,0.32,1)",
        "toast-in": "toast-in 200ms cubic-bezier(0.23,1,0.32,1)",
        "pulse-ring": "pulse-ring 2.2s cubic-bezier(0.23,1,0.32,1) infinite",
      },
      keyframes: {
        "sheet-up": {
          "0%": { transform: "translateY(100%)" },
          "100%": { transform: "translateY(0)" },
        },
        "toast-in": {
          "0%": { transform: "translateY(8px)", opacity: "0" },
          "100%": { transform: "translateY(0)", opacity: "1" },
        },
        "pulse-ring": {
          "0%": { transform: "scale(0.9)", opacity: "0.6" },
          "70%": { transform: "scale(1.6)", opacity: "0" },
          "100%": { transform: "scale(1.6)", opacity: "0" },
        },
      },
    },
  },
  plugins: [],
};
