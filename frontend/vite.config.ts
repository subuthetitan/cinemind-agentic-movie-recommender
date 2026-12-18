import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const proxy = { '/api': { target: 'http://127.0.0.1:8103', changeOrigin: false } }
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 3103, host: '127.0.0.1', proxy },
  preview: { port: 3103, host: '127.0.0.1', strictPort: true, proxy },
  build: { chunkSizeWarningLimit: 900 },
})
