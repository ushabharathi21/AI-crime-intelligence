import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Proxy rules: ONLY match paths that are real FastAPI backend routes.
// React client-side routes (e.g. /dashboard, /network/syndicates) are
// handled by the browser router and never hit the proxy.
// Rule of thumb: proxy paths must exactly match a FastAPI router prefix.

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,        // bind to 0.0.0.0 so localhost resolves correctly
    strictPort: false, // try next port if 5173 is busy

    proxy: {
      // Auth endpoints: /auth/login, /auth/otp/*, /auth/refresh, /auth/me, /auth/logout
      '/auth': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },

      // Audit logs endpoint: /audit/logs
      '/audit': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },

      // FIR list endpoint: /firs?district=...
      '/firs': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },

      // FIR detail endpoint: /fir/{id}
      '/fir': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },

      // Analytics: /analytics/hotspots, /analytics/trend-alerts
      '/analytics': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },

      // Network graph: /network/graph, /network/syndicates, /network/suspect/*
      '/network': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },

      // Predictive: /predictive/risk-scores, /predictive/anomaly-queue
      '/predictive': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },

      // Dashboard summary API: /dashboard/summary
      // NOTE: Must use exact path — NOT just /dashboard, which would intercept
      //       the React route /dashboard and return FastAPI 404.
      '/dashboard/summary': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },

      // Officer directory: /officers, /officers/{id}
      '/officers': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },

      // Chatbot: /chatbot/ask
      '/chatbot': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },
    },
  },
});
