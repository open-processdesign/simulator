import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath, URL } from "node:url";
import type { Plugin } from "vite";
import { isFurther, LANGUAGES } from "../i18n/languages.ts";
import type { EngineSource } from "../engine/source.ts";

/** Files in `public` that the app needs without a network. */
const PUBLIC = ["favicon.svg", "manifest.webmanifest", "icons/icon-192.png"];

/**
 * A file of a font that only some languages need: the font, the sheet that names it, or the empty script that Vite leaves out at the
 * end. One file that does not exist would stop the whole service worker. The sheet of the app names these fonts too, but does not
 * declare them.
 */
const isScriptFont = (file: { fileName: string; type: string; source?: unknown }) => /noto-sans-[^/]*\.(woff2?|js)$/.test(file.fileName)
  || (file.type === "asset" && file.fileName.endsWith(".css") && /@font-face\s*\{[^}]*Noto Sans/.test(String(file.source)));

export function offlineFiles(bundle: Record<string, Parameters<typeof isScriptFont>[0] & { facadeModuleId?: string | null }>) {
  const built = Object.keys(bundle).filter((file) => !/(^|\/)engine-test[^/]*$|\.map$/.test(file) && file !== "index.html" && !file.startsWith("engine/")).sort();
  // Further startup languages and their fonts are kept when used (T1434, T1444).
  const further = new Set(LANGUAGES.filter(isFurther).map((l) => Object.values(bundle).find((f) => f.type === "chunk" && f.facadeModuleId?.endsWith(`virtual:texts/${l}`))?.fileName));
  // The drawing in three dimensions, with three.js, comes when it is opened (T1542).
  for (const file of Object.values(bundle)) if (file.type === "chunk" && /\/plant3d\/(PlantSection\.tsx|gltf\.ts)$/.test(file.facadeModuleId ?? "")) further.add(file.fileName);
  const later = (file: string) => LANGUAGES.some((l) => isFurther(l) && file.startsWith(`assets/analysis-${l}-`));
  const files = ["./", ...built.filter((file) => !further.has(file) && !later(file) && !isScriptFont(bundle[file])), ...PUBLIC];
  // A first visit to Analysis can be offline. The page fetches the texts of a further language ahead (views.ts), and they are kept then.
  for (const language of LANGUAGES.filter((l) => !isFurther(l))) {
    if (!files.some((file) => file.startsWith(`assets/analysis-${language}-`) && file.endsWith(".json"))) {
      throw new Error(`sw.js leaves out the Analysis texts for ${language}`);
    }
  }
  return files;
}

/** Writes `sw.js` with the list of built files (T173). */
export function serviceWorker(source: EngineSource): Plugin {
  return {
    name: "opd-service-worker",
    apply: "build",
    // A file in the list that was not written would leave the site without its service worker, and nobody would see why.
    writeBundle({ dir }) {
      const listed = JSON.parse(readFileSync(`${dir}/sw.js`, "utf8").match(/const FILES = (\[.*?\]);/s)![1]) as string[];
      const absent = listed.filter((file) => file !== "./" && !existsSync(`${dir}/${file}`));
      if (absent.length) this.error(`sw.js lists files that the build has not written: ${absent.join(", ")}`);
      const needed = [...readFileSync(`${dir}/index.html`, "utf8").matchAll(/(?:src|href)="\.\/(assets\/[^"]+)"/g)].map((m) => m[1]);
      const missing = needed.filter((file) => !listed.includes(file));
      if (missing.length) this.error(`sw.js leaves out files that the first page needs without a network: ${missing.join(", ")}`);
    },
    generateBundle(_, bundle) {
      const files = offlineFiles(bundle);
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
