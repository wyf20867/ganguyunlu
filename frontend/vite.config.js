import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 端口与后端代理支持环境变量覆盖，便于与其它占用 5173 / 8000 的项目并存于同一台机器。
// 不设置时保持原有默认：前端 5173、后端 127.0.0.1:8000。
export default defineConfig({
  plugins: [vue()],
  base: './',
  server: {
    port: Number(process.env.VITE_PORT || 5173),
    proxy: {
      '/api': {
        target: process.env.VITE_API_TARGET || 'http://127.0.0.1:8000',
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    chunkSizeWarningLimit: 1600
  }
})
