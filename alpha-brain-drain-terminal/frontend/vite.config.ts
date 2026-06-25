import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The dev server proxies /api → the FastAPI backend on :8000 so the browser sees
// a single origin (no CORS dance) and the frontend can use relative URLs.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5180,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
