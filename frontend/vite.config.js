// Settings for Vite, the tool that serves the interface while developing
// (`npm run dev`) and bundles it for hosting (`npm run build`).
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    // The interface runs on http://localhost:5173, the Python API on port 8000.
    // Every request to /api/... is passed on to the API, so the code in
    // src/api.js never needs to know where the API lives.
    proxy: { "/api": "http://localhost:8000" },
  },
});
