import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { describe, expect, it } from "vitest";
import { engineSource } from "@/engine/source";
import { PYODIDE_VERSION, PYPI_WHEELS } from "@/engine/versions";
import { isFurther, LANGUAGES } from "@/i18n/languages";
import { offlineFiles } from "./plugin";

const ORIGIN = "https://example.org/simulator/";
const ENGINE = { cache: "opd-engine-new", from: ["https://cdn.example/py/", "https://files.example/thermo.whl"] };

/** Runs `worker.js` on a small stand-in for the browser's caches and network. */
function start(network: (url: string) => Response | Promise<Response>, names: string[] = [], files = ["./", "assets/app.js"]) {
  const stores = new Map<string, Map<string, Response>>(names.map((n) => [n, new Map()]));
  const key = (r: string | Request) => new URL(typeof r === "string" ? r : r.url, ORIGIN).href;
  const open = async (name: string) => {
    if (!stores.has(name)) stores.set(name, new Map());
    const store = stores.get(name)!;
    return {
      match: async (r: string | Request) => store.get(key(r))?.clone(),
      put: async (r: string | Request, answer: Response) => { store.set(key(r), answer); },
      addAll: async (rs: { url: string }[]) => { for (const r of rs) store.set(key(r.url), await network(key(r.url))); },
    };
  };
  const caches = {
    open, keys: async () => [...stores.keys()], delete: async (n: string) => stores.delete(n),
    match: async (r: string) => { for (const s of stores.values()) if (s.has(key(r))) return s.get(key(r))!.clone(); return undefined; },
  };
  const handlers: Record<string, (event: unknown) => void> = {};
  const self = {
    registration: { scope: ORIGIN }, skipWaiting: async () => {}, clients: { claim: async () => {} },
    addEventListener: (type: string, run: (event: unknown) => void) => { handlers[type] = run; },
  };
  const code = readFileSync("src/sw/worker.js", "utf8")
    .replace("= __VERSION__", '= "v2"').replace("= __FILES__", `= ${JSON.stringify(files)}`).replace("= __ENGINE__", `= ${JSON.stringify(ENGINE)}`);
  const get = async (r: string | Request) => network(key(r));
  class PlainRequest { url: string; constructor(url: string) { this.url = url; } }
  new Function("self", "caches", "fetch", "Request", code)(self, caches, get, PlainRequest);
  const life = async (type: string) => { let done: unknown; handlers[type]({ waitUntil: (p: unknown) => { done = p; } }); await done; };
  const ask = async (url: string, mode = "cors", method = "GET") => {
    let answer: Promise<Response> | undefined;
    handlers.fetch({ request: { url, mode, method }, respondWith: (p: Promise<Response>) => { answer = p; } });
    return answer && (await answer).text();
  };
  return { stores, life, ask };
}

describe("service worker (T173)", () => {
  it("pre-caches the Analysis texts of the main languages and keeps those of a further language once used (T1576)", async () => {
    const analysis = LANGUAGES.map((l) => `assets/analysis-${l}-hash.json`);
    const bundle = Object.fromEntries([
      ...analysis.map((fileName) => [fileName, { type: "asset", fileName, source: "{}" }]),
      ...LANGUAGES.map((l) => [`assets/${l}-hash.js`, { type: "chunk", facadeModuleId: `\0virtual:texts/${l}`, fileName: `assets/${l}-hash.js`, code: "" }]),
    ]);
    const files = offlineFiles(bundle);
    for (const language of LANGUAGES) {
      expect(files.includes(`assets/${language}-hash.js`)).toBe(!isFurther(language));
      expect(files.includes(`assets/analysis-${language}-hash.json`)).toBe(!isFurther(language));
    }
    let online = true;
    const sw = start((url) => { if (!online) throw new TypeError("offline"); return new Response(url); }, [], files);
    await sw.life("install");
    const german = `${ORIGIN}assets/analysis-de-hash.json`;
    await sw.ask(german);
    online = false;
    expect(await sw.ask(`${ORIGIN}${analysis[0]}`)).toBe(`${ORIGIN}${analysis[0]}`);
    expect(await sw.ask(german)).toBe(german);
  });

  it("opens the app and the engine without a network after one visit", async () => {
    let online = true;
    const sw = start((url) => { if (!online) throw new TypeError("offline"); return new Response(url); });
    await sw.life("install");
    await sw.ask("https://cdn.example/py/python.wasm");
    online = false;
    expect(await sw.ask(ORIGIN, "navigate")).toBe(ORIGIN);
    expect(await sw.ask(`${ORIGIN}assets/app.js`)).toBe(`${ORIGIN}assets/app.js`);
    expect(await sw.ask("https://cdn.example/py/python.wasm")).toBe("https://cdn.example/py/python.wasm");
  });

  it("shows a new version of the page while online", async () => {
    let text = "old";
    const sw = start(() => new Response(text));
    await sw.life("install");
    text = "new";
    expect(await sw.ask(ORIGIN, "navigate")).toBe("new");
  });

  it("does not keep a failed download, and leaves other addresses alone", async () => {
    const sw = start(() => new Response("no", { status: 503 }));
    await sw.ask("https://cdn.example/py/a.whl");
    expect(sw.stores.get(ENGINE.cache)!.size).toBe(0);
    expect(await sw.ask("https://other.example/x")).toBeUndefined();
    expect(await sw.ask(ORIGIN, "cors", "POST")).toBeUndefined();
  });

  it("removes old versions but the last one", async () => {
    const sw = start((url) => new Response(url), ["opd-shell-a", "opd-shell-b", "opd-engine-old", "something-else"]);
    await sw.life("install");
    await sw.life("activate");
    expect([...sw.stores.keys()].sort()).toEqual(["opd-shell-b", "opd-shell-v2", "something-else"]);
  });
});

describe("engine source", () => {
  it("names the cache after the versions in use", () => {
    expect(engineSource({}).cache).toBe(`opd-engine-${PYODIDE_VERSION}_fluids-1.3.1_chemicals-1.5.2_thermo-0.6.1_ht-1.2.0`);
    expect(engineSource({ VITE_PYODIDE_URL: "/py/", VITE_WHEELS: "/w/a-1.0-py3-none-any.whl" })).toMatchObject({ pyodide: "/py/", wheels: ["/w/a-1.0-py3-none-any.whl"] });
  });

  it("uses the Pyodide version of the npm package and wheels from PyPI", () => {
    expect(createRequire(import.meta.url)("pyodide/package.json").version).toBe(PYODIDE_VERSION);
    expect(PYPI_WHEELS.every((w) => w.startsWith("https://files.pythonhosted.org/packages/") && w.endsWith("-py3-none-any.whl"))).toBe(true);
  });
});
