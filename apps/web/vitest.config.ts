import { defineConfig } from 'vitest/config';

// Kept separate from vite.config.ts: vitest 2 ships its own Vite 5 internally.
export default defineConfig({
  esbuild: { jsx: 'automatic' },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    css: false,
  },
});
