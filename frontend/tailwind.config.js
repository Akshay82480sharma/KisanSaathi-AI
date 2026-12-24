/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        page: '#f1f4ee',
        line: '#d5dccf',
        ink: '#17231a',
        muted: '#55624f',
        leaf: { DEFAULT: '#1f4d2b', soft: '#e3ecdf', mid: '#7fa886' },
        mustard: { DEFAULT: '#f4b400', soft: '#fdf0c4', dark: '#7a5200' },
        danger: { DEFAULT: '#b3261e', soft: '#fbe6e3' },
      },
      fontFamily: {
        sans: ['Mukta', '"Nirmala UI"', '"Noto Sans Devanagari"', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
