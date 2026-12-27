import { createServer } from "vite";

/** Loads a source file through Vite, which fills in the Python files that it imports. */
export async function loadFromVite(path) {
  const vite = await createServer({ appType: "custom", logLevel: "error", server: { middlewareMode: true, ws: false } });
  try {
    return await vite.ssrLoadModule(path);
  } finally {
    await vite.close();
  }
}
