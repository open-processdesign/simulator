import { readFileSync } from "node:fs";
import { fileURLToPath, URL } from "node:url";
import type { Plugin } from "vite";
import { translated, type Translation } from "./further.ts";
import { isFurther, LANGUAGES } from "./languages.ts";
import { withPairs, type Pairs } from "./pairs.ts";

const PREFIX = "virtual:texts/";
const file = (name: string) => fileURLToPath(new URL(`../../locales/${name}.json`, import.meta.url));

const read = (name: string) => JSON.parse(readFileSync(file(name), "utf8"));

/** All texts of one language as the app shows them, and how many of them are English for want of a translation. */
export function textsOf(language: string): { all: Record<string, unknown>; missing: string[] } {
  const own = isFurther(language) ? "en" : language;
  const all = withPairs(read(own), read("tools") as Pairs, own === "tr" ? 1 : 0);
  return isFurther(language) ? translated(all, read(`more/${language}`) as Translation, language) : { all, missing: [] };
}

/** `virtual:texts/<language>`: all texts of one language, so that a visit loads only its own (T1023); `virtual:texts/all`: how to load each. */
export function texts(): Plugin {
  return {
    name: "opd-texts",
    resolveId: (id) => (id.startsWith(PREFIX) ? `\0${id}` : undefined),
    load(id) {
      if (!id.startsWith(`\0${PREFIX}`)) return;
      const language = id.slice(PREFIX.length + 1);
      if (language === "all") return { code: `export default {${LANGUAGES.map((l) => `${JSON.stringify(l)}: () => import("${PREFIX}${l}")`).join(", ")}};`, map: null };
      for (const name of isFurther(language) ? ["en", "tools", `more/${language}`] : [language, "tools"]) this.addWatchFile(file(name));
      const { all, missing } = textsOf(language);
      if (missing.length) this.info(`${language}: ${missing.length} texts without a translation are shown in English`);
      return { code: `export default JSON.parse(${JSON.stringify(JSON.stringify(all))});`, map: null };
    },
    // The page asks for the texts together with the main script, not after it.
    transformIndexHtml: {
      order: "post",
      handler(_, { bundle, filename }) {
        if (!bundle || !filename.endsWith("index.html")) return;
        const files = Object.fromEntries(LANGUAGES.map((l) => [l, Object.values(bundle).find((f) => f.type === "chunk" && f.facadeModuleId === `\0${PREFIX}${l}`)?.fileName]));
        const code = `var f=${JSON.stringify(files)},l="en";try{l=localStorage.getItem("opd.language")||l}catch(e){}var a=document.createElement("link");a.rel="modulepreload";a.crossOrigin="";a.href="./"+(f[l]||f.en);document.head.append(a)`;
        return [{ tag: "script", children: code, injectTo: "head-prepend" }];
      },
    },
  };
}
