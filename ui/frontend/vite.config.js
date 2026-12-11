import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: [
      // The clip editor lives in its own folder, ../../editor/web, and shares this app's React.
      { find: "@editor", replacement: here("../../editor/web/index.js") },
      { find: /^react\/jsx-runtime$/, replacement: here("node_modules/react/jsx-runtime.js") },
      { find: /^react$/, replacement: here("node_modules/react/index.js") },
    ],
  },
  server: {
    fs: { allow: [here("../.."),] },
    // In development, send API calls to the Python server.
    proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: true } },
  },
});
