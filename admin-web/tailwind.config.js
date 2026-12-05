/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,ts}'],
  theme: {
    extend: {
      colors: {
        ink: '#0f172a',
        paper: '#f8fafc',
        line: '#e2e8f0',
        muted: '#64748b',
        accent: '#1d4ed8',
      },
    },
  },
  plugins: [],
}
