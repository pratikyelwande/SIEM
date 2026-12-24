import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react-swc";
import { defineConfig } from "vite";

function port(name: string, fallback: number) {
  const value = Number(process.env[name] ?? fallback);
  if (!Number.isInteger(value) || value < 1 || value > 65535) {
    throw new Error(`Invalid ${name}`);
  }
  return value;
}

export default defineConfig(() => ({
  server: {
    host: "127.0.0.1",
    port: port("SIEM_UI_PORT", 5187),
    strictPort: true,
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${port("SIEM_DJANGO_PORT", 18014)}`,
        changeOrigin: false,
      },
    },
  },
  plugins: [react()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
}));
