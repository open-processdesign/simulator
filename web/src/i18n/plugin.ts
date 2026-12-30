import { readFileSync } from "node:fs";
import { fileURLToPath, URL } from "node:url";
import type { Plugin } from "vite";
import { outsideAnalysis, sharedAnalysisKeys, splitAnalysis } from "./analysisSplit.ts";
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

const DEV_ANALYSIS = "/@opd-analysis-texts/";

/** Build one startup module and one Analysis JSON asset per language. */
export function texts(): Plugin {
  let shared: ReturnType<typeof sharedAnalysisKeys> | undefined;
  let building = false;
  const catalogs = (language: string) => {
    const { all, missing } = textsOf(language);
    shared ??= sharedAnalysisKeys(textsOf("en").all, outsideAnalysis());
    return { ...splitAnalysis(all, shared), missing };
  };
  return {
    name: "opd-texts",
    configResolved: (config) => { building = config.command === "build"; },
    buildStart() { shared = undefined; },
    // In development the JSON is served from the source catalogs, with no build output on disk.
    configureServer(server) {
      server.watcher.on("change", () => { shared = undefined; });
      server.middlewares.use(DEV_ANALYSIS.slice(0, -1), (request, response, next) => {
        const language = request.url?.slice(1);
        if (!(LANGUAGES as readonly string[]).includes(language ?? "")) return next();
        response.setHeader("Content-Type", "application/json; charset=utf-8");
        response.end(JSON.stringify(catalogs(language!).later));
      });
    },
    resolveId: (id) => (id.startsWith(PREFIX) ? `\0${id}` : undefined),
    load(id) {
      if (!id.startsWith(`\0${PREFIX}`)) return;
      const language = id.slice(PREFIX.length + 1);
      if (language === "all") return { code: `export default {${LANGUAGES.map((l) => `${JSON.stringify(l)}: () => import("${PREFIX}${l}")`).join(", ")}};`, map: null };
      const watchLanguage = (l: string) => {
        for (const name of isFurther(l) ? ["en", "tools", `more/${l}`] : [l, "tools"]) this.addWatchFile(file(name));
      };
      if (language === "analysis") {
        const urls = LANGUAGES.map((l) => {
          if (!building) return `${JSON.stringify(l)}: ${JSON.stringify(DEV_ANALYSIS + l)}`;
          watchLanguage(l);
          const ref = this.emitFile({ type: "asset", name: `analysis-${l}.json`, source: JSON.stringify(catalogs(l).later) });
          return `${JSON.stringify(l)}: import.meta.ROLLUP_FILE_URL_${ref}`;
        });
        return { code: `export default {${urls.join(", ")}};`, map: null };
      }
      watchLanguage(language);
      const { start, missing } = catalogs(language);
      if (missing.length) this.info(`${language}: ${missing.length} texts without a translation are shown in English`);
      return { code: `export default JSON.parse(${JSON.stringify(JSON.stringify(start))});`, map: null };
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
