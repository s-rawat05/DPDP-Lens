import type { Config } from 'tailwindcss';

/**
 * Design tokens from docs/SPEC.md section 14. Values live as CSS variables in
 * src/styles/tokens.css; Tailwind only points at them so there is one source of truth.
 */
const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        base: 'var(--bg-base)',
        blob: {
          peach: 'var(--bg-blob-peach)',
          pink: 'var(--bg-blob-pink)',
          lav: 'var(--bg-blob-lav)',
        },
        glass: {
          DEFAULT: 'var(--glass-bg)',
          strong: 'var(--glass-bg-strong)',
        },
        ink: {
          1: 'var(--text-1)',
          2: 'var(--text-2)',
          label: 'var(--text-label)',
        },
        accent: {
          DEFAULT: 'var(--accent)',
          soft: 'var(--accent-soft)',
          strong: 'var(--accent-strong)',
        },
        ok: { fg: 'var(--ok-fg)', bg: 'var(--ok-bg)' },
        flag: { fg: 'var(--flag-fg)', bg: 'var(--flag-bg)' },
        fail: { fg: 'var(--fail-fg)', bg: 'var(--fail-bg)' },
        info: { fg: 'var(--info-fg)', bg: 'var(--info-bg)' },
        orb: { coral: '#F0785A', pink: '#F3A6B5' },
      },
      borderRadius: {
        card: 'var(--r-card)',
        tile: 'var(--r-tile)',
        pill: 'var(--r-pill)',
        round: 'var(--r-btn-round)',
      },
      boxShadow: {
        glass: 'var(--glass-shadow)',
        pill: '0 4px 14px rgba(70, 50, 110, 0.08), 0 1px 2px rgba(70, 50, 110, 0.06)',
        lift: '0 14px 36px rgba(70, 50, 110, 0.12), inset 0 1px 0 rgba(255, 255, 255, 0.6)',
      },
      fontFamily: {
        sans: ['Poppins', 'Noto Sans Devanagari', 'system-ui', 'sans-serif'],
        deva: ['Noto Sans Devanagari', 'Poppins', 'system-ui', 'sans-serif'],
      },
      fontSize: {
        label: ['11px', { lineHeight: '16px', letterSpacing: '0.08em' }],
        body: ['14px', '22px'],
        title: ['18px', '24px'],
        hero: ['34px', '42px'],
      },
      height: { pill: '34px', icon: '36px' },
      spacing: { pill: '34px', icon: '36px' },
    },
  },
  plugins: [],
};

export default config;
