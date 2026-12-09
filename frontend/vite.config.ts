/**
 * Vite 构建工程配置
 *
 * 职责说明：
 * - 启用 React 与 Tailwind CSS v4 Vite 插件
 * - 配置 `vite-plugin-pwa` 支持手机端添加到主屏幕
 * - 开发环境将 `/api` 请求代理至本地 FastAPI 后端 (`http://localhost:8000`)
 */
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { VitePWA } from 'vite-plugin-pwa';

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: false, // 使用 public/manifest.webmanifest
    }),
  ],
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
});
