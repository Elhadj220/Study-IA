/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./templates/**/*.html"],
  theme: {
    extend: {
      colors: {
        ink: "#101828",
        violet: "#6d5dfb",
        "violet-dark": "#5646e0",
        mint: "#19c7a0",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
      },
      boxShadow: {
        soft: "0 20px 50px rgba(16, 24, 40, 0.08)",
      },
      backgroundImage: {
        brand: "linear-gradient(135deg, #6d5dfb, #8f7cff 55%, #19c7a0)",
      },
    },
  },
  plugins: [],
};
