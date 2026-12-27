/// <reference types="vitest/config" />
import { fileURLToPath, URL } from "node:url";
import { readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig, loadEnv } from "vite";
import { logicalSides } from "./src/css/logical.ts";
import { enginePack } from "./src/engine/pack.ts";
import { engineSource } from "./src/engine/source.ts";
import { texts } from "./src/i18n/plugin.ts";
import { serviceWorker } from "./src/sw/plugin.ts";

// `base` is relative so the build also works under GitHub Pages (/simulator/).
export default defineConfig(({ mode }) => ({
  base: "./",
  // Shown in the reports a user prepares (T1020): version, and the commit when GitHub builds the site.
  define: { __APP_VERSION__: JSON.stringify([JSON.parse(readFileSync(new URL("./package.json", import.meta.url), "utf8")).version, process.env.GITHUB_SHA?.slice(0, 7)].filter(Boolean).join(" ")) },
  plugins: [react(), tailwindcss(), texts(), enginePack(mode === "production"), serviceWorker(engineSource(loadEnv(mode, import.meta.dirname)))],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
      "@design": fileURLToPath(new URL("../design", import.meta.url)),
      "@locales": fileURLToPath(new URL("./locales", import.meta.url)),
    },
  },
  css: { postcss: { plugins: [logicalSides()] } },
  server: { fs: { allow: [".."] } },
  // Pyodide ships its own loader; let it load its files at run time instead of pre-bundling.
  optimizeDeps: { exclude: ["pyodide"] },
  worker: { format: "es", plugins: () => [enginePack(mode === "production")] },
  build: {
    rollupOptions: {
      input: {
        main: fileURLToPath(new URL("./index.html", import.meta.url)),
        "engine-test": fileURLToPath(new URL("./engine-test.html", import.meta.url)),
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    // The measurement in Node (`npm run spike:engine`) has no page to set up.
    setupFiles: process.env.PYODIDE_DIST ? [] : ["./src/test/setup.ts"],
    css: false,
    exclude: ["e2e/**", "**/node_modules/**", "**/dist/**", ...(process.env.PYODIDE_DIST ? [] : ["**/*.spike.test.ts"])],
  },
}));
