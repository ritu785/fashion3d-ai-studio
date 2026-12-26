/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        serif: ['"Playfair Display"', 'Georgia', 'serif'],
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      colors: {
        ivory: '#FAF8F5',
        alabaster: '#F3EFE9',
        obsidian: '#111111',
        charcoal: '#2E2E32',
        stone: '#E5E0D8',
        champagne: '#B4925A',
      },
    },
  },
  plugins: [],
};
