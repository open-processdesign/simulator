import { readFileSync } from "node:fs";
import { fileURLToPath, URL } from "node:url";
import type { Plugin } from "vite";
import { withPairs, type Pairs } from "./pairs.ts";

const PREFIX = "virtual:texts/";
const file = (name: string) => fileURLToPath(new URL(`../../locales/${name}.json`, import.meta.url));

/** `virtual:texts/en` and `virtual:texts/tr`: all texts of one language, so that a visit loads only its own (T1023). */
export function texts(): Plugin {
  return {
    name: "opd-texts",
    resolveId: (id) => (id.startsWith(PREFIX) ? `\0${id}` : undefined),
    load(id) {
      if (!id.startsWith(`\0${PREFIX}`)) return;
      const language = id.slice(PREFIX.length + 1);
      this.addWatchFile(file(language));
      this.addWatchFile(file("tools"));
      const read = (name: string) => JSON.parse(readFileSync(file(name), "utf8"));
      const all = withPairs(read(language), read("tools") as Pairs, language === "tr" ? 1 : 0);
      return { code: `export default JSON.parse(${JSON.stringify(JSON.stringify(all))});`, map: null };
    },
    // The page asks for the texts together with the main script, not after it.
    transformIndexHtml: {
      order: "post",
      handler(_, { bundle, filename }) {
        if (!bundle || !filename.endsWith("index.html")) return;
        const files = Object.fromEntries(["en", "tr"].map((l) => [l, Object.values(bundle).find((f) => f.type === "chunk" && f.facadeModuleId === `\0${PREFIX}${l}`)?.fileName]));
        const code = `var f=${JSON.stringify(files)},l="en";try{l=localStorage.getItem("opd.language")||l}catch(e){}var a=document.createElement("link");a.rel="modulepreload";a.crossOrigin="";a.href="./"+(f[l]||f.en);document.head.append(a)`;
        return [{ tag: "script", children: code, injectTo: "head-prepend" }];
      },
    },
  };
}
