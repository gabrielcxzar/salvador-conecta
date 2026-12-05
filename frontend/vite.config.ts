import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({mode}) => ({
  plugins: [react(), tailwindcss()],
  server: { proxy: { '/api': loadEnv(mode, '.', '').VITE_BACKEND || 'http://127.0.0.1:8000' } },
}))
