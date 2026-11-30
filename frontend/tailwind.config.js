import animate from "tailwindcss-animate";
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    container: { center: true, padding: "1rem", screens: { "2xl": "1280px" } },
    extend: {
      fontFamily: { sans: ["'Plus Jakarta Sans'", "system-ui", "sans-serif"] },
      colors: {
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: { DEFAULT: "hsl(var(--primary))", foreground: "hsl(var(--primary-foreground))" },
        secondary: { DEFAULT: "hsl(var(--secondary))", foreground: "hsl(var(--secondary-foreground))" },
        muted: { DEFAULT: "hsl(var(--muted))", foreground: "hsl(var(--muted-foreground))" },
        accent: { DEFAULT: "hsl(var(--accent))", foreground: "hsl(var(--accent-foreground))" },
        destructive: { DEFAULT: "hsl(var(--destructive))", foreground: "hsl(var(--destructive-foreground))" },
        card: { DEFAULT: "hsl(var(--card))", foreground: "hsl(var(--card-foreground))" },
        forest: { 50: "#effaf3", 100: "#d8f3e2", 200: "#b3e6c8", 300: "#80d2a7", 400: "#4bb781", 500: "#289b66", 600: "#1a7d52", 700: "#166444", 800: "#145038", 900: "#11422f", 950: "#08251a" },
        teal: { 50: "#effcfa", 100: "#c8f6ef", 200: "#92ece0", 300: "#55dbcc", 400: "#25c1b3", 500: "#0ca598", 600: "#07847c", 700: "#0a6964", 800: "#0d5450", 900: "#104643" },
        sky: { 50: "#eff8ff", 100: "#dbeefe", 500: "#3b82f6", 600: "#2563eb", 700: "#1d4ed8" },
      },
      borderRadius: { lg: "var(--radius)", md: "calc(var(--radius) - 2px)", sm: "calc(var(--radius) - 4px)", xl: "1rem", "2xl": "1.25rem" },
      boxShadow: {
        soft: "0 1px 2px rgba(16,24,40,.04), 0 4px 16px -4px rgba(16,24,40,.08)",
        lift: "0 2px 4px rgba(16,24,40,.04), 0 12px 32px -8px rgba(16,24,40,.14)",
      },
      keyframes: {
        "fade-in": { from: { opacity: 0, transform: "translateY(4px)" }, to: { opacity: 1, transform: "none" } },
        float: { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-8px)" } },
        drift: { "0%": { transform: "translateX(-10%)" }, "100%": { transform: "translateX(110%)" } },
      },
      animation: { "fade-in": "fade-in .3s ease-out", float: "float 6s ease-in-out infinite", drift: "drift 30s linear infinite" },
    },
  },
  plugins: [animate],
};
