/** @type {import('tailwindcss').Config} */
module.exports = {
  dark: ["class"],
  content: [
    "./pages/**/*.{js,ts,jsx,tsx}",
    "./components/**/*.{js,ts,jsx,tsx}",
    "./app/**/*.{js,ts,jsx,tsx}",
    "./app/**/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        charcoal: "#0f172a",
        elevated: "#141414",
        border: "#262626",
        gold: "#D4AF37",
        purple: "#A855F7",
        goldLight: "#E8C469",
        goldDark: "#A0832F",
      },
      borderWidth: {
        "1": "1px",
      },
    },
  },
  plugins: [
    function({addUtilities}) {
      const reducedMotion = {
        ".reduce-motion *": {
          animationDuration: "0ms !important",
          transitionDuration: "0ms !important",
        },
      }
      addUtilities(reducedMotion, ["reduce-motion"])
    },
  ],
}