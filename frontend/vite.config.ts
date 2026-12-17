import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";


// 配置 React 开发环境和 FastAPI 请求代理
export default defineConfig({
  plugins: [react()],

  server: {
    // 设置前端开发服务器地址
    host: "127.0.0.1",

    // 设置前端开发服务器端口
    port: 5173,

    // 将前端 API 请求转发到 FastAPI 后端
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,

        // 保留 /api/v1 前缀以匹配 FastAPI 路由
      },
    },
  },
});