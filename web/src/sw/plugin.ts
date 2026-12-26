import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { fileURLToPath, URL } from "node:url";
import type { Plugin } from "vite";
import type { EngineSource } from "../engine/source.ts";

/** Files in `public` that the app needs without a network. */
const PUBLIC = ["favicon.svg", "manifest.webmanifest", "icons/icon-192.png"];

/** Writes `sw.js` with the list of built files (T173). */
export function serviceWorker(source: EngineSource): Plugin {
  return {
    name: "opd-service-worker",
    apply: "build",
    generateBundle(_, bundle) {
      const built = Object.keys(bundle).filter((file) => !/(^|\/)engine-test[^/]*$|\.map$/.test(file) && file !== "index.html" && !file.startsWith("engine/")).sort();
      const files = ["./", ...built, ...PUBLIC];
      const code = readFileSync(fileURLToPath(new URL("./worker.js", import.meta.url)), "utf8");
      const hash = createHash("sha256").update(code).update(JSON.stringify(files));
      for (const file of Object.values(bundle)) hash.update(file.type === "chunk" ? file.code : file.source);
      for (const file of PUBLIC) hash.update(readFileSync(fileURLToPath(new URL(`../../public/${file}`, import.meta.url))));
      const constants: Record<string, unknown> = {
        __VERSION__: hash.digest("hex").slice(0, 12),
        __FILES__: files,
        __ENGINE__: { cache: source.cache, from: [source.pyodide, ...source.wheels, "./engine/"] },
      };
      this.emitFile({
        type: "asset", fileName: "sw.js",
        source: code.replace(/__(VERSION|FILES|ENGINE)__/g, (name) => JSON.stringify(constants[name])),
      });
    },
  };
}
