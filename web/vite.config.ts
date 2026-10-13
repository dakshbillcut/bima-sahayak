import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Build output goes to web/dist, which prototype/app.py serves. The demo
// therefore needs Python only; Node is needed to *edit* the UI, not to run it.
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  base: "./",
  build: { outDir: "dist", emptyOutDir: true, sourcemap: false },
  define: {
    // `npm run dev:fixtures` serves recorded responses with no backend, so the
    // owner can redesign without Python running.
    __USE_FIXTURES__: JSON.stringify(mode === "fixtures"),
  },
  server: {
    port: 5173,
    proxy: mode === "fixtures" ? undefined : { "/api": "http://127.0.0.1:8000" },
  },
}));
