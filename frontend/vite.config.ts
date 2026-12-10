import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

const backend = process.env.VITE_BACKEND_URL || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: backend, changeOrigin: true },
      '/ws': { target: backend.replace(/^http/, 'ws'), ws: true },
      '/docs': backend,
      '/openapi.json': backend,
    },
  },
  build: { chunkSizeWarningLimit: 2500 },
  test: { environment: 'jsdom', include: ['tests/unit/**/*.spec.ts'], testTimeout: 30000 },
} as any)
