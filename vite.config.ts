import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// In development the Django API runs on :8000; proxying keeps the app same-origin.
const apiTarget = process.env.VITE_PROXY_TARGET ?? "http://127.0.0.1:8000";

const proxy = {
  "/api": { target: apiTarget, changeOrigin: false },
  "/admin": { target: apiTarget, changeOrigin: false },
  "/static": { target: apiTarget, changeOrigin: false },
};

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
  ],
  server: {
    port: 5173,
    strictPort: true,
    proxy,
  },
  preview: {
    proxy,
  },
});
