import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#fff5ef",
          100: "#ffe6d5",
          200: "#ffc9a8",
          300: "#ffa372",
          400: "#ff7d3d",
          500: "#ff5a1f",
          600: "#e74416",
          700: "#bf3613",
          800: "#7a230b",
          900: "#3d1106",
        },
      },
      borderRadius: {
        xl: "0.75rem",
        "2xl": "1rem",
      },
    },
  },
  plugins: [],
};

export default config;
