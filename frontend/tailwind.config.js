/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        obsidian: {
          950: '#06090f',
          900: '#0b111b',
          850: '#101826',
          800: '#152033',
          700: '#1f2f47',
        },
        signal: {
          cyan: '#06b6d4',
          amber: '#f59e0b',
          emerald: '#10b981',
          crimson: '#ef4444',
          violet: '#8b5cf6',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
};
