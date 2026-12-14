import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const { DJANGO_ORIGIN } = loadEnv(mode, process.cwd(), 'DJANGO_')
  return {
    plugins: [react()],
    server: {
      proxy: {
        '/api/': { target: DJANGO_ORIGIN || 'http://127.0.0.1:8000', changeOrigin: true },
      },
    },
  }
})
