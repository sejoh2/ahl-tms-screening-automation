import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Built files go to engine/app_dist, which the engine serves. `npm run dev` proxies the API to the engine.
export default defineConfig({
  plugins: [react()],
  build: { outDir: "../engine/app_dist", emptyOutDir: true },
  server: { proxy: { "/api": "http://localhost:8000", "/runs": "http://localhost:8000" } },
});
