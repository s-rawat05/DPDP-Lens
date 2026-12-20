import { defineConfig, type ProxyOptions } from 'vite';
import react from '@vitejs/plugin-react';

const API_TARGET = 'http://localhost:8080';

/** /api -> FastAPI. Plain HTTP (no websockets); SSE streams pass straight through. */
const apiProxy: ProxyOptions = {
  target: API_TARGET,
  changeOrigin: false,
  ws: false,
  // Keep long-lived Server-Sent Events open (no proxy timeout).
  timeout: 0,
  proxyTimeout: 0,
};

/**
 * /p/{org}/n/{notice}: the public notice page. Browser navigations (Accept: text/html) get the
 * SPA's index.html; fetches with Accept: application/json and the POST actions go to the API.
 */
const publicPagesProxy: ProxyOptions = {
  target: API_TARGET,
  changeOrigin: false,
  ws: false,
  bypass(req) {
    const accept = req.headers.accept ?? '';
    if (req.method === 'GET' && accept.includes('text/html')) return '/index.html';
    return undefined;
  },
};

const proxy: Record<string, ProxyOptions> = {
  '/api': apiProxy,
  '^/p/.*': publicPagesProxy,
};

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true, proxy },
  preview: { port: 5173, strictPort: true, proxy },
  build: { sourcemap: false, chunkSizeWarningLimit: 700 },
});
