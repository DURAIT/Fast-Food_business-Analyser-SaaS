/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#f3ecdf",
        ink: "#1f1a17",
        saffron: "#e07a2f",
        chili: "#9a3412",
        leaf: "#0f766e",
        card: "#fffaf3",
        line: "#eadfce",
      },
      fontFamily: {
        sans: ["Outfit", "Segoe UI", "sans-serif"],
        display: ["Fraunces", "Georgia", "serif"],
      },
      boxShadow: {
        card: "0 12px 30px rgba(80, 40, 10, 0.06)",
      },
    },
  },
  plugins: [],
};
