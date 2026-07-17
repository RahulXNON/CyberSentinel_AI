import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Dev-only proxy so `npm run dev` talks to the local API without CORS.
// In Docker, nginx serves the built bundle and proxies /api the same way.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
});
