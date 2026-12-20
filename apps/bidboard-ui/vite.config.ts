/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import type { Plugin } from "vite";
import { defineConfig } from "vite";

/** Vite dev server 404s `/fz-bidboard` without a trailing slash; browsers often omit it. */
function redirectBidboardBase(): Plugin {
  return {
    name: "redirect-bidboard-base",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.url === "/fz-bidboard") {
          res.statusCode = 301;
          res.setHeader("Location", "/fz-bidboard/");
          res.end();
          return;
        }
        next();
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), redirectBidboardBase()],
  base: "/fz-bidboard/",
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ["./src/test/setup.ts"],
  },
  server: {
    host: "0.0.0.0",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/health": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});