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
        // Palette from user: #282726, #54504C, #86817C, #D6CAB0
        charcoal: {
          DEFAULT: "#282726",
          900: "#1D1C1B",
          800: "#373432",
          700: "#54504C",
        },
        taupe: {
          DEFAULT: "#54504C",
          light: "#6E6963",
          dark: "#3F3C39",
        },
        stonewarm: {
          DEFAULT: "#86817C",
          light: "#A9A49F",
          dark: "#66625E",
        },
        sand: {
          DEFAULT: "#D6CAB0",
          soft: "#EFEAE0",
          muted: "#E3DAC8",
          deep: "#B9A886",
          ink: "#4E4534",
        },
        // Keep semantic aliases mapped cleanly to the new palette
        navy: {
          DEFAULT: "#282726",
          800: "#3F3C39",
          700: "#54504C",
          900: "#1D1C1B",
        },
        brand: {
          blue: "#54504C",
          indigo: "#86817C",
          bg: "#F7F6F3",
          success: "#3F6248",
          warning: "#8B6E35",
          error: "#943A33",
        },
        // Remap neutral slate tones to warm charcoal/stone neutrals
        slate: {
          50: "#F7F6F3",
          100: "#EFECE6",
          200: "#E2DDD4",
          300: "#CEC7BA",
          400: "#A29C96",
          500: "#86817C",
          600: "#635E59",
          700: "#54504C",
          800: "#3A3734",
          900: "#282726",
          950: "#1D1C1B",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(40, 39, 38, 0.04), 0 1px 3px rgba(40, 39, 38, 0.06)",
        elevated: "0 12px 32px -12px rgba(40, 39, 38, 0.16)",
      },
    },
  },
  plugins: [],
};

export default config;
