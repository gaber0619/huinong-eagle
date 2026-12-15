import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 开发时前端跑在 5173，后端跑在 5000。
// 浏览器只认 5173，所以把 /api 开头的请求转发给后端，避免跨域。
// 上线时 npm run build 出的静态文件可以交给 Flask 托管，这个代理就不需要了。
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
    },
  },
})
