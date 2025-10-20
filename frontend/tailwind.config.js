/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: [
    "./index.html",
    "./src/**/*.{ts,tsx,js,jsx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#f5f5ff",
          100: "#ebecff",
          200: "#d7d8ff",
          300: "#b3b5ff",
          400: "#7c7eff",
          500: "#5254ff",
          600: "#3638e6",
          700: "#2b2dcc",
          800: "#2022a3",
          900: "#1b1d82",
        },
        midnight: {
          50: "#f6f6f7",
          100: "#e7e8ea",
          200: "#cfd1d5",
          300: "#b6b8be",
          400: "#9da0a7",
          500: "#83878f",
          600: "#6a6e77",
          700: "#51545c",
          800: "#383a41",
          900: "#232429",
          950: "#141517",
        },
      },
    },
  },
  plugins: [],
};
