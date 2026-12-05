import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Send /api/* to the FastAPI backend, so the app can call "/api/..." directly
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
