/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// In development the Vite server proxies /api to the FastAPI backend.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: Object.fromEntries(["/api", "/docs", "/openapi.json"].map((p) => [p, { target: process.env.VITE_API_PROXY ?? "http://127.0.0.1:8000", changeOrigin: true }])),
  },
  test: {
    environment: "jsdom",
    globals: true,
    testTimeout: 20000,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
