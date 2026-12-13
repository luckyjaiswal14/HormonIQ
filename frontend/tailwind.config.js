/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: '#101828', clinical: '#173B66', brand: { DEFAULT: '#3978F6', 600: '#2c63d6', 50: '#eef4ff' }, cyan2: '#69D4F2',
        ok: '#16A394', warn: '#E8A33A', alert: '#E76F7A',
        bg: 'rgb(var(--bg) / <alpha-value>)', card: 'rgb(var(--card) / <alpha-value>)', fg: 'rgb(var(--fg) / <alpha-value>)',
        muted: 'rgb(var(--muted) / <alpha-value>)', line: 'rgb(var(--line) / <alpha-value>)', soft: 'rgb(var(--soft) / <alpha-value>)',
      },
      fontFamily: { sans: ['"Inter Variable"', 'Inter', 'system-ui', 'sans-serif'], display: ['"Plus Jakarta Sans Variable"', '"Plus Jakarta Sans"', 'Inter', 'sans-serif'] },
      boxShadow: { card: '0 1px 2px rgb(16 24 40 / .04), 0 8px 24px -12px rgb(16 24 40 / .10)', glow: '0 0 0 1px rgb(57 120 246 / .25), 0 10px 40px -10px rgb(57 120 246 / .45)' },
      borderRadius: { '2xl': '1.1rem', '3xl': '1.5rem' },
      keyframes: { floaty: { '0%,100%': { transform: 'translateY(0)' }, '50%': { transform: 'translateY(-8px)' } }, pulseRing: { '0%': { transform: 'scale(.8)', opacity: '.6' }, '100%': { transform: 'scale(1.6)', opacity: '0' } }, shimmer: { '100%': { transform: 'translateX(100%)' } } },
      animation: { floaty: 'floaty 6s ease-in-out infinite', ring: 'pulseRing 2.6s ease-out infinite' },
    },
  },
  plugins: [],
}
