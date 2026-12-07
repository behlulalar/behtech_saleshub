/** @type {import('tailwindcss').Config} */

// "Atölye defteri" paleti: Tailwind'in parlak hazır renkleri yerine kırık, toprak tonlu karşılıkları.
// Uygulamadaki tüm bg-blue-100 / text-emerald-700 vb. sınıflar otomatik olarak bu tonlara geçer.
function hsl(h, s, l) {
  s /= 100
  l /= 100
  const k = (n) => (n + h / 30) % 12
  const a = s * Math.min(l, 1 - l)
  const f = (n) => Math.round(255 * (l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)))))
  return `#${[f(0), f(8), f(4)].map((x) => x.toString(16).padStart(2, '0')).join('')}`
}
const STEPS = { 50: 96.5, 100: 91, 200: 84, 300: 73, 400: 60, 500: 48, 600: 39, 700: 31, 800: 25, 900: 19, 950: 11 }
function muted(h, s) {
  return Object.fromEntries(Object.entries(STEPS).map(([k, l]) => [k, hsl(h, k <= 100 ? s * 1.1 : s, l)]))
}
const stone = muted(50, 9)

export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        surface: {
          50: 'rgb(var(--surface-50) / <alpha-value>)',
          100: 'rgb(var(--surface-100) / <alpha-value>)',
          200: 'rgb(var(--surface-200) / <alpha-value>)',
          300: 'rgb(var(--surface-300) / <alpha-value>)',
          400: 'rgb(var(--surface-400) / <alpha-value>)',
          500: 'rgb(var(--surface-500) / <alpha-value>)',
          800: 'rgb(var(--surface-800) / <alpha-value>)',
          900: 'rgb(var(--surface-900) / <alpha-value>)',
        },
        card: 'rgb(var(--card) / <alpha-value>)',
        sig: 'rgb(var(--sig) / <alpha-value>)',
        'sig-ink': 'rgb(var(--sig-ink) / <alpha-value>)',
        brand: {
          50: 'rgb(var(--brand-50) / <alpha-value>)',
          100: 'rgb(var(--brand-100) / <alpha-value>)',
          200: 'rgb(var(--brand-200) / <alpha-value>)',
          300: 'rgb(var(--brand-300) / <alpha-value>)',
          400: 'rgb(var(--brand-400) / <alpha-value>)',
          500: 'rgb(var(--brand-500) / <alpha-value>)',
          600: 'rgb(var(--brand-600) / <alpha-value>)',
          700: 'rgb(var(--brand-700) / <alpha-value>)',
          800: 'rgb(var(--brand-800) / <alpha-value>)',
          900: 'rgb(var(--brand-900) / <alpha-value>)',
        },
        slate: stone,
        gray: stone,
        zinc: stone,
        neutral: stone,
        stone,
        red: muted(8, 52),
        rose: muted(355, 38),
        pink: muted(340, 30),
        fuchsia: muted(310, 20),
        purple: muted(285, 18),
        violet: muted(265, 18),
        indigo: muted(225, 22),
        blue: muted(208, 30),
        sky: muted(198, 30),
        cyan: muted(188, 26),
        teal: muted(172, 22),
        emerald: muted(140, 22),
        green: muted(105, 24),
        lime: muted(68, 50),
        yellow: muted(48, 52),
        amber: muted(38, 46),
        orange: muted(22, 48),
      },
      fontFamily: {
        sans: ['"Host Grotesk"', '-apple-system', 'system-ui', 'sans-serif'],
        mono: ['"Spline Sans Mono"', 'ui-monospace', 'Menlo', 'monospace'],
        // Başlıklar da Host Grotesk: serifli başlıklar elendi (font laboratuvarı, 2026-12-07)
        display: ['"Host Grotesk"', '-apple-system', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        sm: '3px',
        DEFAULT: '4px',
        md: '5px',
        lg: '6px',
        xl: '8px',
        '2xl': '10px',
        '3xl': '12px',
      },
      backgroundImage: {
        'brand-gradient': 'linear-gradient(0deg, rgb(var(--surface-900)) 0%, rgb(var(--surface-900)) 100%)',
        'brand-gradient-h': 'linear-gradient(90deg, rgb(var(--surface-900)) 0%, rgb(var(--surface-900)) 100%)',
        'brand-subtle': 'linear-gradient(180deg, rgb(var(--surface-50)) 0%, rgb(var(--surface-100)) 100%)',
      },
    },
  },
  plugins: [],
}
