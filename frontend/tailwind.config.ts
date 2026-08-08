import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        risk: {
          low: "#15803d",
          medium: "#b45309",
          high: "#b91c1c",
        },
      },
    },
  },
  plugins: [],
};

export default config;
