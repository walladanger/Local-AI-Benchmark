import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
import { viteSingleFile } from "vite-plugin-singlefile";
export default defineConfig(() => ({
  plugins: [
    react(),
    tailwind(),
    ...(process.env.PREVIEW ? [viteSingleFile()] : []),
  ],
  build: {
    outDir: process.env.PREVIEW ? "../preview" : "dist",
    emptyOutDir: true,
    chunkSizeWarningLimit: 1500,
  },
}));
