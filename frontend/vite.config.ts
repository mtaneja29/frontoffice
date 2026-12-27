import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  // GitHub Pages serves the site from a folder named after the repo.
  base: "/frontoffice/",
  plugins: [react()],
  // The in-browser simulator uses the real Python files, which are outside this folder.
  server: { fs: { allow: [".", "../model", "../backend/data"] } },
  // Pyodide finds its own files while it runs, and Vite's faster start would move it away from them.
  optimizeDeps: { exclude: ["pyodide"] },
  worker: { format: "es" },
});
