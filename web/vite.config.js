import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En desarrollo (npm run dev) la SPA corre en :5173 y reenvía /api al
// servidor Python (:8080, python main.py --web). En producción el backend
// sirve web/dist directo.
export default defineConfig({
  plugins: [react()],    server: {
    port: 5173,
    proxy: {
      // El backend corre por defecto en 8080 (python main.py --web)
      "/api": "http://127.0.0.1:8080",
    },
  },
  build: {
    outDir: "dist",
  },
});
