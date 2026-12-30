import { readdirSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, URL } from "node:url";
import { flat, type Texts } from "./check.ts";

const namespace = "analysis";
const sourceFile = /\.[jt]sx?$/;

/** Include shared Analysis modules, following imports from the rest of the app without crossing the route's loading gate. */
export function outsideAnalysis(root = fileURLToPath(new URL("../", import.meta.url))) {
  const analysis = resolve(root, "analysis").replaceAll("\\", "/") + "/";
  const view = analysis + "AnalysisPage.tsx";
  const route = resolve(root, "views.ts").replaceAll("\\", "/");
  const sources = new Map(readdirSync(root, { recursive: true, encoding: "utf8" })
    .filter((file) => sourceFile.test(file) && !/\.(test|spec|d)\.[jt]sx?$/.test(file) && !/^test[/\\]/.test(file))
    .map((file) => {
      const path = resolve(root, file);
      return [path.replaceAll("\\", "/"), readFileSync(path, "utf8")];
    }));
  const outside = [...sources.keys()].filter((file) => !file.startsWith(analysis));
  const seen = new Set(outside);
  for (const file of outside) {
    // Treat any quoted local module path as an edge, including re-exports and dynamic imports.
    for (const [, specifier] of sources.get(file)!.matchAll(/["'`]((?:@\/|\.{1,2}\/)[\w./-]+)["'`]/g)) {
      const path = (specifier.startsWith("@/") ? resolve(root, specifier.slice(2)) : resolve(dirname(file), specifier)).replaceAll("\\", "/");
      if (!path.startsWith(analysis)) continue;
      const imported = [path, ...[".ts", ".tsx", ".js", ".jsx", "/index.ts", "/index.tsx"].map((ext) => path + ext)]
        .find((candidate) => sources.has(candidate));
      if (!imported || seen.has(imported) || (file === route && imported === view)) continue;
      seen.add(imported);
      outside.push(imported);
    }
  }
  return outside.map((file) => [file, sources.get(file)!] as const);
}

const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Keep literal keys and the families they name. Template substitutions are wildcards, retaining any literal suffix. */
export function sharedAnalysisKeys(english: Texts, sources: Iterable<readonly [string, string]>) {
  const keys = Object.keys(flat(english[namespace] as Texts, namespace + "."));
  const shared = new Set<string>();
  for (const [file, source] of sources) {
    for (const [, , key] of source.matchAll(/(["'`])(analysis\.(?:[\w.-]|\$\{[^}]*\})*)\1/g)) {
      const pattern = new RegExp("^" + key.split(/\$\{[^}]*\}/).map(escape).join(".*")
        + (key.endsWith(".") ? "" : "(?:$|\\.|_(?:zero|one|two|few|many|other)$)"));
      const matches = keys.filter((candidate) => pattern.test(candidate));
      if (!matches.length) throw new Error(`${file}: no Analysis text matches ${key}`);
      for (const match of matches) shared.add(match);
    }
  }
  return shared;
}

/** Partition the translated tree without changing its values, including language-specific plural forms. */
export function splitAnalysis(all: Texts, shared: ReadonlySet<string>) {
  const plural = /_(zero|one|two|few|many|other)$/;
  const forms = new Set([...shared].map((key) => key.replace(plural, "")));
  function split(tree: Texts, prefix: string): [Texts, Texts] {
    const start: Texts = {}, later: Texts = {};
    for (const [name, value] of Object.entries(tree)) {
      const key = prefix + name;
      if (value && typeof value === "object" && !Array.isArray(value)) {
        const [common, analysis] = split(value as Texts, key + ".");
        if (Object.keys(common).length) start[name] = common;
        if (Object.keys(analysis).length) later[name] = analysis;
      } else if (forms.has(key.replace(plural, "")) || (Array.isArray(value) && value.some((_, i) => shared.has(`${key}.${i}`)))) {
        start[name] = value;
      } else {
        later[name] = value;
      }
    }
    return [start, later];
  }
  const [start, later] = split(all.analysis as Texts, namespace + ".");
  return { start: { ...all, analysis: start }, later: { analysis: later } };
}
