/** Brand palette is built around #00AEEF (brand-500). Text on brand-500 uses brand-950 (>7:1); white text uses brand-700 or darker (>5:1). */
module.exports = {
  content: ["./app/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#EFFAFE", 100: "#D4F2FC", 200: "#A6E5F9", 300: "#6FD4F6", 400: "#33C0F2", 500: "#00AEEF",
          600: "#0092CB", 700: "#00739F", 800: "#0A5676", 900: "#083F57", 950: "#052B3D",
        },
      },
      fontFamily: { sans: ["Segoe UI", "system-ui", "-apple-system", "Roboto", "Helvetica Neue", "Arial", "sans-serif"] },
      boxShadow: { card: "0 1px 2px rgba(5,43,61,.06), 0 4px 16px rgba(5,43,61,.06)" },
    },
  },
  plugins: [],
};
