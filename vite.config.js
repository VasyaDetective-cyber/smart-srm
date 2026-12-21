import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const apiProxy = {
  target: 'http://127.0.0.1:8000',
  changeOrigin: true,
  bypass(req) {
    if (req.headers.accept && req.headers.accept.includes('text/html')) {
      return '/index.html'
    }
  },
}

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/customers': apiProxy,
      '/contacts': apiProxy,
      '/deals': apiProxy,
      '/activities': apiProxy,
      '/dashboard': apiProxy,
      '/users': apiProxy,
    },
  },
})
