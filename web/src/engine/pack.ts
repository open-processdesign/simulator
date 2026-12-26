import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath, URL } from "node:url";
import type { Plugin } from "vite";
import { PYODIDE_VERSION, PYPI_WHEELS } from "./versions.ts";

/** Files made by `scripts/engine-pack.mjs`, by what they hold (T1305). */
export interface EnginePack { python: string; engine: string; late: string; chemicals: string; names: string }

export const PACK_FOLDER = fileURLToPath(new URL("../../.engine-pack/", import.meta.url));
const ENGINE = fileURLToPath(new URL("../../../engine/opd_engine/", import.meta.url));

/** Changes with the text of the engine, the versions of the packages and the format of the pack. */
export function sourcesKey(format: number): string {
  const hash = createHash("sha256").update(JSON.stringify([format, PYODIDE_VERSION, PYPI_WHEELS]));
  for (const path of (readdirSync(ENGINE, { recursive: true }) as string[]).filter((p) => p.endsWith(".py")).sort()) {
    hash.update(path.replaceAll("\\", "/")).update("\0").update(readFileSync(join(ENGINE, path))).update("\0");
  }
  return hash.digest("hex").slice(0, 12);
}

const ID = "virtual:engine-pack";

/** Puts the pack into the built site as `engine/…` and tells the engine worker the names; without a pack the worker gets null. */
export function enginePack(use: boolean): Plugin {
  const manifest = join(PACK_FOLDER, "manifest.json");
  const pack = use && existsSync(manifest) ? (JSON.parse(readFileSync(manifest, "utf8")) as { files: EnginePack }).files : null;
  return {
    name: "opd-engine-pack",
    resolveId: (id) => (id === ID ? `\0${ID}` : undefined),
    load: (id) => (id === `\0${ID}` ? `export default ${JSON.stringify(pack)};` : undefined),
    generateBundle() {
      for (const name of Object.values(pack ?? {})) this.emitFile({ type: "asset", fileName: `engine/${name}`, source: readFileSync(join(PACK_FOLDER, name)) });
    },
  };
}
