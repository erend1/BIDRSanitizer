import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const framePolicyHeaders = {
  "Content-Security-Policy": "frame-ancestors 'none'",
};

export default defineConfig({
  plugins: [
    react(),
    {
      name: "bidr-html-entry",
      // Webpack injects its own bundle into the shared HTML template.
      transformIndexHtml: {
        order: "pre",
        handler() {
          return [
            {
              tag: "script",
              attrs: { type: "module", src: "/src/main.tsx" },
              injectTo: "body",
            },
          ];
        },
      },
    },
  ],
  server: {
    host: "127.0.0.1",
    port: 4173,
    strictPort: true,
    // React Fast Refresh injects an inline script that the CSP blocks.
    hmr: false,
    headers: framePolicyHeaders,
    proxy: {
      "/api": {
        target: process.env.BIDR_DEV_API_TARGET ?? "http://127.0.0.1:8765",
        changeOrigin: true,
      },
    },
  },
  preview: {
    host: "127.0.0.1",
    headers: framePolicyHeaders,
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
