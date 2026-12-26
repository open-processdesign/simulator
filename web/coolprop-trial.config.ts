import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vitest/config";

/** Trial T1325, not for main: runs `trials/coolprop/boot.spike.test.ts` without the page set-up of the other tests. */
const path = (p: string) => fileURLToPath(new URL(p, import.meta.url));
export default defineConfig({
  root: path(".."),
  resolve: { alias: { "@": path("./src"), pyodide: path("./node_modules/pyodide"), vitest: path("./node_modules/vitest") } },
  test: { include: ["trials/coolprop/boot.spike.test.ts"], environment: "node" },
});
