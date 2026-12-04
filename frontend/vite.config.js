import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  server: {
    host: '0.0.0.0', // 支持局域网IP访问
    port: Number(process.env.DS_PORT || 5173),
    proxy: {
      '/api': {
        target: process.env.DS_API_TARGET || 'http://localhost:5001',
        changeOrigin: true,
        secure: false,
        followRedirects: true
      },
      '/upload': {
        target: process.env.DS_API_TARGET || 'http://localhost:5001',
        changeOrigin: true,
        secure: false
      }
    }
  }
})
