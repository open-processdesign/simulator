/**
 * Tries the site the way a visitor does and compares its answers with those of another version (T1332).
 *
 *   npm run try-site                                                       # the live site
 *   npm run try-site -- dist                                               # a build of this folder
 *   npm run try-site -- https://… --before ../../old/web/dist              # every number beside those of an older build
 *   npm run try-site -- dist --only examples,tools --match column          # some parts, examples and tools with this in their name
 *   npm run try-site -- --only tools --share 2/3                           # the second third of the tools, for machines side by side
 *
 * Parts: `examples` opens every example from the File menu, runs it and opens every section of its results;
 * `reboiler` rates a thermosiphon, a forced-circulation and a kettle reboiler; `tools` presses Calculate once in every tool of the
 * Analysis page as it stands (a tool that needs a flowsheet gets the first of BASES that it accepts); `offline` solves without a
 * network after one visit; `beginner` adds units by click and runs with a missing input, in Turkish; `phone` and `languages` solve at 390 px and in Turkish and English and look for text that does not fit or is missing.
 *
 * `sequences` compares the distillation sequences of three alkanes down to costs and verdicts, on a computer in English and on a phone in
 * Turkish, then opens the best one, saves it, opens the file and solves both (T1376).
 *
 * `further` solves the same flowsheet in every further language, opens all views and sections, and looks at the direction and the font
 * of the page (T1451). `steps` opens the calculation of results with its range of use and published cases (T1409–T1411).
 * `advice` presses Calculate for every advice on every example, holds the table on the screen against the engine's answer, and opens and runs each changed copy;
 * `--shots folder` keeps a picture of the page for each of them.
 *
 * Reported as a problem: no convergence, an error message, anything the console calls an error, a failed request, and
 * NaN, undefined or a key of a missing translation on the screen. Exit 1 if there is one. A number that differs from
 * the older build by more than `--tolerance` (relative, default 1e-9) is listed, but is not a problem by itself.
 * `--save f.json` keeps every answer. Needs Playwright's Chromium or E2E_CHROME. `WORKERS` pages work side by side (default 4).
 */
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { chromium } from "@playwright/test";
import { isFurther, LANGUAGES } from "../src/i18n/languages.ts";
import { textsOf } from "../src/i18n/plugin.ts";
import { serve } from "./serve.mjs";

const LIVE = "https://open-processdesign.github.io/simulator/";
const PARTS = ["examples", "reboiler", "tools", "offline", "phone", "languages", "beginner", "sequences", "steps", "further", "advice"];
const { values: options, positionals } = parseArgs({
  allowPositionals: true,
  options: { before: { type: "string" }, only: { type: "string", default: PARTS.join() }, match: { type: "string", default: "" }, share: { type: "string", default: "1/1" }, save: { type: "string" }, shots: { type: "string" }, tolerance: { type: "string", default: "1e-9" } },
});
const WORKERS = Number(process.env.WORKERS ?? 4);
const parts = options.only.split(",");
const [share, shares] = options.share.split("/").map(Number);
if (parts.some((p) => !PARTS.includes(p))) throw new Error(`--only takes ${PARTS.join(", ")}`);

const read = (path) => JSON.parse(readFileSync(new URL(path, import.meta.url), "utf8"));
const texts = Object.fromEntries(LANGUAGES.map((language) => [language, textsOf(language).all]));
/** The words on the screen for a key of the locales. */
const say = (key, language = "en") => {
  const found = key.split(".").reduce((node, part) => node?.[part], texts[language]);
  if (typeof found !== "string") throw new Error(`No text ${key} (${language})`);
  return found;
};
const EXAMPLES = readdirSync(fileURLToPath(new URL("../../examples/", import.meta.url))).filter((f) => f.endsWith(".opd.json")).sort()
  .map((file) => ({ id: file.replace(".opd.json", ""), title: read(`../../examples/${file}`).name }));
const example = (id) => EXAMPLES.find((e) => e.id === id);

/** Flowsheets for the tools that need one, in this order; the first that a tool accepts is used. */
const BASES = ["benzene-toluene-rigorous-column", "hda-benzene-plant-template", "toluene-cooler-shell-and-tube", "ethanol-extractive-distillation", "two-stage-co2-membranes", "acetone-absorber-stripper"];
/** Tools whose button is not the one of their form: what to press, after choosing something where the tool asks for it. */
const BUTTONS = { quality: "analysis.quality.run", validation: "analysis.validation.run", hazop: "safety.hazop.prepare", processes: "analysis.processes.solve", profiles: "analysis.profiles.solve", sequences: "analysis.sequences.compare" };
/** Lists, and tools that show their numbers without a button. */
const NO_BUTTON = ["film", "tray_equations", "data_library", "tags", "material_schedule", "alarms", "sheets", "hazards", "compatibility", "safety_report", "class_check", "revisions"];

/** In the page: what the engine is asked and what it answers, with every digit. */
function record() {
  const seen = (window.trial = { ready: false, kept: false, failed: null, open: 0, last: 0, answers: [] });
  const Original = window.Worker;
  window.Worker = class extends Original {
    asked = new Map();
    constructor(url, options) {
      super(url, options);
      this.addEventListener("message", ({ data }) => {
        seen.last = performance.now();
        if (data?.type === "ready") seen.ready = true;
        if (data?.type === "kept") seen.kept = true;
        if (data?.type === "failed") seen.failed = data.error;
        const name = this.asked.get(data?.id);
        if (!name || data.type === "partial") return;
        this.asked.delete(data.id);
        seen.open--;
        seen.answers.push({ name, ms: data.ms, error: data.type === "error" ? data.error : undefined, result: data.result });
      });
    }
    postMessage(message, ...rest) {
      if (message?.type === "simulate" || message?.type === "calculate") {
        this.asked.set(message.id, message.name ?? "simulate");
        seen.open++;
      }
      super.postMessage(message, ...rest);
    }
  };
}

const problems = [];
/** Adds what the page complains about to `problems`, under the name of what is being tried. */
function watch(page, site) {
  const at = { name: "opening the site" };
  const add = (text) => {
    problems.push({ site: site.name, at: at.name, text: text.slice(0, 600) });
    console.error(`  ${site.name}, ${at.name}: ${text.slice(0, 600)}`);
  };
  page.on("pageerror", (error) => add(`uncaught: ${error.message}`));
  // Without a network the drawing in three dimensions is missing on purpose until it was opened once (T1542, sw/plugin.ts).
  const leftOut = (url = "") => at.offline && /\/assets\/PlantSection-[^/]*\.js$/.test(url);
  page.on("console", (message) => message.type() === "error" && !leftOut(message.location().url) && add(`console: ${message.text()} ${message.location().url ?? ""}`));
  page.on("requestfailed", (request) => !at.offline && request.failure()?.errorText !== "net::ERR_ABORTED" && add(`request failed: ${request.url()} ${request.failure()?.errorText}`));
  page.on("response", (response) => response.status() >= 400 && add(`HTTP ${response.status()}: ${response.url()}`));
  return { at, add };
}

/** A new visitor. */
async function visitor(browser, site, settings = {}) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "en-US", ...settings });
  await context.addInitScript(record);
  const page = await context.newPage();
  page.setDefaultTimeout(30_000);
  const watched = watch(page, site);
  await page.goto(site.url);
  return { context, page, ...watched, close: () => context.close() };
}

async function engineReady(page) {
  await page.waitForFunction(() => window.trial.ready || window.trial.failed, null, { timeout: 180_000 });
  const failed = await page.evaluate(() => window.trial.failed);
  if (failed) throw new Error(`the engine did not start: ${failed}`);
}

/** The list with this label; the label holds the list, so its text goes on with the options. */
const choice = (page, name) => page.locator("main label").filter({ hasText: new RegExp(`^\\s*${name}`) }).locator("select").first();

async function open(page, title, language = "en") {
  await page.getByRole("button", { name: say("file.menu", language), exact: true }).click();
  await page.getByRole("menuitem", { name: title, exact: true }).click();
  const skip = page.getByRole("button", { name: say("tour.skip", language), exact: true });
  if (await skip.isVisible()) await skip.click();
}

/** Waits for what a page asks by itself when it opens, so that no late answer is taken for that of the button. */
async function quiet(page) {
  await page.waitForTimeout(300);
  await page.waitForFunction(() => window.trial.open === 0, null, { timeout: 60_000, polling: 100 });
}

/** What the engine answers to `act`, once it has had nothing to do for half a second. */
async function answersTo(page, act, timeout = 180_000, name = "") {
  const before = await page.evaluate(() => window.trial.answers.length);
  await act();
  await page.waitForFunction(([n, wanted]) => window.trial.answers.slice(n).some((a) => a.name.includes(wanted)) && window.trial.open === 0 && performance.now() - window.trial.last > 500, [before, name], { timeout, polling: 100 });
  return page.evaluate((n) => window.trial.answers.slice(n), before);
}

/** Wrong text on the screen: numbers that are none, and keys of missing translations. */
async function wrongText(page, add, where) {
  const text = await page.locator("main").innerText();
  for (const found of new Set(text.match(/\bNaN\b|\bundefined\b|\bInfinity\b|\[object \w+\]|\{\{\w+\}\}|\b(?:analysis|results|flowsheet|issues|safety|quantities|run|status_bar|trace|evidence|methods|advice|numbers|flowsheets)\.[a-z_]+(?:\.[a-z_]+)*\b/g))) add(`${where}: “${found}” on the screen`);
}

/** Keeps a picture of the window. */
async function shot(page, name) {
  if (!options.shots) return;
  mkdirSync(options.shots, { recursive: true });
  await page.screenshot({ path: `${options.shots}/${name}.png` });
}

const short = (result) => ({ converged: result.converged, issues: result.issues, results: Object.fromEntries(Object.entries(result.document?.results ?? {}).filter(([key]) => key !== "timestamp")) });
const messages = (issues, severity) => (issues ?? []).filter((i) => i.severity === severity).map((i) => i.message_key);

async function solve(page, language = "en") {
  // Views ask the engine for other things meanwhile; only the answer to Run counts.
  const answer = (await answersTo(page, () => page.getByRole("button", { name: say("actions.run", language), exact: true }).click(), undefined, "simulate")).find((a) => a.name === "simulate");
  if (answer.error) throw new Error(answer.error);
  return { ...short(answer.result), ms: answer.ms };
}

/** Opens every section of the results. */
async function sections(page, add, language = "en") {
  await page.evaluate(() => { location.hash = "#/results"; });
  const items = page.getByRole("navigation", { name: say("results.sections_label", language) }).getByRole("button");
  await items.first().waitFor();
  const names = await items.allInnerTexts();
  for (let k = 0; k < names.length; k++) {
    await items.nth(k).click();
    await wrongText(page, add, names[k].trim());
  }
  return names.length;
}

/** Gives up on `work` after `ms`, also when the page itself no longer answers. */
async function limit(ms, work) {
  let timer;
  try {
    return await Promise.race([work(), new Promise((_, fail) => { timer = setTimeout(() => fail(new Error(`no answer within ${ms / 1000} s`)), ms); })]);
  } finally {
    clearTimeout(timer);
  }
}

/** Shares `list` among a few pages, each with its own visitor. */
async function together(browser, site, list, work, settings) {
  const queue = [...list];
  await Promise.all(Array.from({ length: Math.min(WORKERS, queue.length) }, async () => {
    const guest = await visitor(browser, site, settings);
    try {
      await engineReady(guest.page);
      for (let item; (item = queue.shift()); ) await work(guest, item);
    } finally {
      await guest.close();
    }
  }));
}

const TRY = {
  async examples(browser, site) {
    const out = {};
    await together(browser, site, EXAMPLES.filter((e) => e.id.includes(options.match)), async ({ page, at, add }, { id, title }) => {
      at.name = id;
      try {
        await open(page, title);
        out[id] = await solve(page);
        const state = await page.getByTestId("run-state").innerText();
        if (!out[id].converged || state !== say("status_bar.converged")) add(`not solved: ${state} ${messages(out[id].issues, "error").join(", ")}`);
        await wrongText(page, add, "flowsheet");
        out[id].sections = await sections(page, add);
        for (const view of ["components", "thermo"]) {
          await page.evaluate((v) => { location.hash = `#/${v}`; }, view);
          await page.locator("main").getByRole("heading").first().waitFor();
          await wrongText(page, add, view);
        }
      } catch (error) {
        add(String(error.message ?? error));
      }
    });
    return out;
  },

  async reboiler(browser, site) {
    const out = {};
    const guest = await visitor(browser, site);
    const { page, at, add } = guest;
    try {
      await engineReady(page);
      await page.evaluate(() => { location.hash = "#/analysis"; });
      await tools(page).filter({ hasText: say("analysis.reboiler.title") }).first().click();
      await choice(page, say("quantities.input_from")).selectOption("typed");
      for (const service of ["thermosiphon", "forced", "kettle"]) {
        at.name = `reboiler, ${service}`;
        await choice(page, say("analysis.reboiler.service")).selectOption(service);
        const [answer] = await answersTo(page, () => page.getByRole("button", { name: say("analysis.calculate"), exact: true }).click());
        out[service] = { answers: [answer] };
        if (answer.error || !answer.result?.ok) add(`no answer: ${answer.error ?? messages(answer.result.issues, "error").join(", ")}`);
        await wrongText(page, add, "answer");
      }
    } catch (error) {
      add(String(error.message ?? error));
    } finally {
      await guest.close();
    }
    return out;
  },

  async tools(browser, site) {
    const out = {};
    const keys = Object.entries(texts.en.analysis).filter(([, v]) => typeof v?.title === "string" && typeof v.intro === "string");
    const keyOf = (title) => keys.find(([, v]) => v.title === title)?.[0] ?? title;
    let names = null;
    for (const base of BASES) {
      const left = names && names.filter((n) => !["calculated", "opened"].includes(out[keyOf(n)]?.state));
      if (left && !left.length) break;
      // Every page opens and solves the flowsheet itself, then takes tools from one list.
      let queue = left && [...left];
      await Promise.all(Array.from({ length: Math.min(WORKERS, left?.length ?? WORKERS) }, async () => {
        const prepare = async () => {
          const guest = await visitor(browser, site);
          const { page, at } = guest;
          at.name = `tools on ${base}`;
          await engineReady(page);
          // A second process, for the tools that compare.
          await open(page, example("benzene-toluene-column").title);
          await open(page, example(base).title);
          if (!(await solve(page)).converged) throw new Error(`${base} is not solved`);
          await page.evaluate(() => { location.hash = "#/analysis"; });
          await tools(page).first().waitFor();
          return guest;
        };
        let guest = await prepare();
        names ??= (await tools(guest.page).allInnerTexts()).map((n) => n.trim()).filter((n) => keyOf(n).includes(options.match)).filter((_, k) => k % shares === share - 1);
        queue ??= [...names];
        for (let name; (name = queue.shift()); ) {
          const { page, at, add } = guest;
          const key = keyOf(name);
          at.name = `tool ${key}, on ${base}`;
          try {
            await limit(key === "validation" ? 600_000 : 120_000, async () => {
              await tools(page).filter({ hasText: new RegExp(`^${name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}$`) }).click();
              await page.getByRole("heading", { level: 1, name, exact: true }).waitFor();
              out[key] = { base, ...(await tryTool(page, key, add)) };
              await wrongText(page, add, "answer");
            });
          } catch (error) {
            out[key] = { base, state: "stopped" };
            add(String(error.message ?? error));
            await limit(5000, guest.close).catch(() => {}); // the calculation may still hold the page
            guest = await prepare();
          }
          console.error(`  ${site.name}, ${key} on ${base}: ${out[key].state} ${out[key].seconds?.toFixed(1) ?? ""} ${out[key].why ?? out[key].errors ?? ""}`);
        }
        await guest.close();
      }));
    }
    return out;
  },

  async offline(browser, site) {
    const guest = await visitor(browser, site);
    const { page, context, at, add } = guest;
    const { id, title } = example("benzene-toluene-column");
    const out = {};
    try {
      at.name = `offline, ${id}`;
      await engineReady(page);
      await open(page, title);
      out.online = await solve(page);
      await page.waitForFunction(() => window.trial.kept && navigator.serviceWorker.controller, null, { timeout: 120_000 });
      at.offline = true;
      await context.setOffline(true);
      await page.reload();
      await engineReady(page);
      await open(page, title);
      out.offline = await solve(page);
      out.offline.sections = await sections(page, add);
      const moved = differences(out.online.results, out.offline.results);
      if (!out.offline.converged || moved.length) add(`another answer without a network: ${moved.slice(0, 3).map((d) => d.place).join("; ")}`);
    } catch (error) {
      add(String(error.message ?? error));
    } finally {
      await guest.close();
    }
    return out;
  },

  async phone(browser, site) {
    const guest = await visitor(browser, site, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
    const { page, at, add } = guest;
    const { id, title } = example("hda-recycle-loop");
    const out = {};
    try {
      at.name = `phone, ${id}`;
      await engineReady(page);
      page.setDefaultTimeout(8000);
      await open(page, title).catch(async () => {
        add("the example in the File menu cannot be pressed; tried again without the welcome card");
        await page.keyboard.press("Escape");
        await page.getByRole("button", { name: say("tour.skip"), exact: true }).click();
        await open(page, title);
      });
      out[id] = await solve(page);
      if (!out[id].converged) add("not solved");
      const fits = async (where) => {
        const width = await page.evaluate(() => document.documentElement.scrollWidth);
        if (width > 390) add(`${where} is ${width} px wide on a phone of 390 px`);
        await wrongText(page, add, where);
      };
      await fits("flowsheet");
      for (const view of ["components", "thermo", "results", "analysis"]) {
        await page.evaluate((v) => { location.hash = `#/${v}`; }, view);
        await page.locator("main").getByRole("heading").first().waitFor();
        await fits(view);
        const list = page.locator("main nav select, main select").first();
        if (view === "results") for (const value of await list.locator("option").evaluateAll((all) => all.map((o) => o.value))) {
          await list.selectOption(value);
          await fits(`results, ${value}`);
        }
      }
    } catch (error) {
      add(String(error.message ?? error));
    } finally {
      await guest.close();
    }
    return out;
  },

  async languages(browser, site) {
    const { title } = example("benzene-toluene-rigorous-column");
    const out = {};
    for (const language of ["en", "tr"]) {
      const guest = await visitor(browser, site);
      const { page, at, add } = guest;
      try {
        at.name = `language ${language}`;
        await page.getByRole("combobox").filter({ has: page.getByRole("option", { name: "Türkçe" }) }).selectOption(language);
        await page.locator(`html[lang=${language}]`).waitFor();
        await engineReady(page);
        await open(page, title, language);
        out[language] = await solve(page, language);
        if (!out[language].converged) add("not solved");
        out[language].sections = await sections(page, add, language);
        for (const view of ["flowsheet", "components", "thermo", "analysis"]) {
          await page.evaluate((v) => { location.hash = `#/${v}`; }, view);
          await page.locator("main").getByRole("heading").first().waitFor();
          await wrongText(page, add, view);
        }
        const all = tools(page, language);
        for (let k = 0; k < await all.count(); k++) {
          await all.nth(k).click();
          await wrongText(page, add, `tool ${(await all.nth(k).innerText()).trim()}`);
        }
      } catch (error) {
        add(String(error.message ?? error));
      } finally {
        await guest.close();
      }
    }
    if (out.en && out.tr && differences(out.en.results, out.tr.results).length) problems.push({ site: site.name, at: "languages", text: "another answer in Turkish than in English" });
    return out;
  },

  async further(browser, site) {
    const { title } = example("benzene-toluene-rigorous-column");
    const out = {}, queue = ["en", ...LANGUAGES.filter(isFurther)].filter((l) => l === "en" || l.includes(options.match));
    await Promise.all(Array.from({ length: Math.min(WORKERS, queue.length) }, async () => {
      for (let language; (language = queue.shift()); ) {
        const guest = await visitor(browser, site);
        const { page, at, add } = guest;
        try {
          at.name = `language ${language}`;
          await page.getByRole("combobox").filter({ has: page.getByRole("option", { name: "Türkçe" }) }).selectOption(language);
          await page.locator(`html[lang=${language}][dir=${language === "ar" ? "rtl" : "ltr"}]`).waitFor();
          await engineReady(page);
          await open(page, title, language);
          out[language] = await solve(page, language);
          if (!out[language].converged) add("not solved");
          await shot(page, `${language}-flowsheet`);
          out[language].sections = await sections(page, add, language);
          for (const view of ["components", "thermo", "analysis"]) {
            await page.evaluate((v) => { location.hash = `#/${v}`; }, view);
            await page.locator("main").getByRole("heading").first().waitFor();
            await wrongText(page, add, view);
            await shot(page, `${language}-${view}`);
          }
          await page.evaluate(() => { location.hash = "#/results/streams"; });
          await page.locator("main table").first().waitFor();
          await shot(page, `${language}-streams`);
          const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
          if (wide > 0) add(`the page is ${wide} px wider than the window`);
        } catch (error) {
          add(String(error.message ?? error));
        } finally {
          await guest.close();
        }
      }
    }));
    for (const [language, r] of Object.entries(out)) if (out.en && differences(out.en.results, r.results).length) problems.push({ site: site.name, at: "further", text: `another answer in ${language} than in English` });
    return out;
  },

  async advice(browser, site) {
    const out = {};
    const figures = ["heating", "cooling", "power", "running_cost", "co2", "capital", "annual_cost"];
    const work = (language) => async ({ page, at, add }, { id, title }) => {
      const key = language === "en" ? id : `${id} ${language}`;
      at.name = `advice, ${key}`;
      const list = (name) => page.getByRole("list", { name: say(`advice.${name}`, language), exact: true }).getByRole("article");
      const tries = [];
      out[key] = { tries };
      try {
        await open(page, title, language);
        const solved = await solve(page, language);
        if (!solved.converged) return add("not solved");
        const [found] = (await answersTo(page, () => page.evaluate(() => { location.hash = "#/results/advice"; }), 300_000, "advise")).filter((a) => a.name === "advise");
        if (found.error || !found.result.ok) return add(`no advice: ${found.error ?? messages(found.result.issues).join(", ")}`);
        await quiet(page);
        const wanted = found.result.advice;
        if (wanted.length && await list("open").count() !== wanted.length) add(`${await list("open").count()} pieces of advice on the screen, ${wanted.length} from the engine`);
        for (let k = 0; k < wanted.length; k++) {
          // The first of those that wait; the engine gives them in the same order.
          const name = await list("open").first().getAttribute("aria-label");
          const started = Date.now();
          const answer = (await answersTo(page, () => list("open").first().getByRole("button", { name: say("advice.calculate", language), exact: true }).click(), 900_000, "try_advice")).find((a) => a.name === "try_advice");
          const row = { id: wanted[k].id, name, seconds: (Date.now() - started) / 1000 };
          tries.push(row);
          if (answer.error) { add(`${row.id}: ${answer.error}`); break; }
          const { outcome, payback, ok, document } = answer.result;
          Object.assign(row, { outcome, payback, figures: answer.result.figures, copy: document?.results?.streams });
          const card = list("calculated").filter({ has: page.getByRole("heading", { name, exact: true }) }).first();
          const text = await card.innerText();
          row.screen = text;
          if (!ok || !text.includes(say(`advice.outcomes.${outcome}`, language))) add(`${row.id}: the engine says ${outcome}, the screen ${text.slice(0, 300)}`);
          for (const f of figures) {
            const value = answer.result.figures[f];
            const cells = await card.locator("tr").filter({ has: page.getByRole("rowheader", { name: new RegExp(`^${say(`advice.figures.${f}`, language)} \\[`) }) }).locator("td").allInnerTexts();
            if (!value || !(value.before || value.after)) { if (cells.length) add(`${row.id}: a row for ${f} that has no value`); continue; }
            const scale = f === "co2" ? 1e-3 : 1;
            const read = (cell) => (cell === "–" ? null : Number(language === "tr" ? cell.replaceAll(".", "").replace(",", ".") : cell.replaceAll(",", "")));
            [value.before, value.after, value.difference].forEach((v, n) => {
              const shown = read(cells[n] ?? "missing");
              if (v === null ? shown !== null : !(Math.abs(shown - v * scale) <= 0.5001)) add(`${row.id}: ${f} is ${v === null ? "open" : v * scale}, on the screen ${cells[n]}`);
            });
          }
          console.error(`  ${key}, ${row.id}: ${outcome}, ${row.seconds.toFixed(0)} s`);
        }
        await wrongText(page, add, "advice");
        const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        if (wide > 0) add(`the page is ${wide} px wider than the window`);
        await shot(page, `advice-${key.replace(" ", "-")}`);
        for (const row of tries.filter((r) => r.copy && language === "en")) {
          await list("calculated").filter({ has: page.getByRole("heading", { name: row.name, exact: true }) }).first().getByRole("button", { name: say("advice.open_copy"), exact: true }).click();
          await page.waitForTimeout(500);
          const again = (await answersTo(page, () => page.getByRole("button", { name: say("actions.run"), exact: true }).click(), 600_000, "simulate")).find((a) => a.name === "simulate");
          const streams = again.result?.document?.results?.streams ?? {};
          row.reopened = !again.error && again.result.converged ? Math.max(...Object.entries(row.copy).flatMap(([s, state]) => ["temperature", "pressure", "molar_flow"].map((q) => {
            const a = state[q]?.value ?? 0, b = streams[s]?.[q]?.value ?? 0;
            return a === b ? 0 : Math.abs(a - b) / Math.max(Math.abs(a), Math.abs(b), 1e-3);
          }))) : null;
          if (row.reopened === null) add(`${row.id}: the opened copy did not solve`);
          else if (row.reopened > 1e-3) add(`${row.id}: the opened copy differs by ${row.reopened.toExponential(1)}`);
          await page.locator("[role=tab][aria-controls=process-editor]").filter({ hasText: title }).first().click();
          await page.evaluate(() => { location.hash = "#/results/advice"; });
          await list("calculated").first().waitFor();
        }
      } catch (error) {
        add(String(error.message ?? error));
        await shot(page, `advice-${key.replace(" ", "-")}-problem`);
      }
    };
    await together(browser, site, EXAMPLES.filter((e) => e.id.includes(options.match)), work("en"));
    if (!options.match) {
      const guest = await visitor(browser, site, { viewport: { width: 390, height: 844 }, locale: "tr-TR" });
      try {
        await guest.page.evaluate(() => { localStorage.setItem("opd.language", "tr"); });
        await guest.page.reload();
        await engineReady(guest.page);
        await work("tr")(guest, example("cumene-unit-800-validation"));
      } finally {
        await guest.close();
      }
    }
    return out;
  },

  async steps(browser, site) {
    const out = {};
    for (const [language, size] of [["en", undefined], ["tr", { width: 390, height: 844 }]]) {
      const guest = await visitor(browser, site, size && { viewport: size });
      const { page, at, add } = guest;
      try {
        at.name = `steps ${language}`;
        await engineReady(page);
        await open(page, example("benzene-toluene-rigorous-column").title);
        out[language] = await solve(page);
        await page.evaluate((l) => { localStorage.setItem("opd.language", l); location.hash = "#/results/streams"; }, language);
        if (language !== "en") {
          // A phone has the choice of the language in its menu; a visitor who comes back has it already.
          await page.reload();
          await engineReady(page);
          out[language] = await solve(page, language);
        }
        const ask = (label) => page.getByRole("button", { name: say("trace.ask", language).replace("{{label}}", label), exact: true }).first();
        await ask(say("properties.density", language)).click();
        const window = page.getByRole("dialog");
        await window.locator("ol li").first().waitFor();
        await shot(page, `steps-${language}-density`);
        await window.getByRole("button", { name: say("studio.close", language) }).click();
        await page.evaluate(() => { location.hash = "#/results/units"; });
        await ask(say("flowsheet.specs.condenser_duty", language)).click();
        await window.locator("ol li").first().waitFor();
        await window.getByText(say("trace.notes.title", language)).first().click();
        const cases = window.locator("section").filter({ has: page.getByRole("heading", { name: say("trace.notes.cases", language) }) });
        await cases.locator("li").first().waitFor({ timeout: 90_000 });
        out[language].cases = await cases.innerText();
        const text = await window.innerText();
        for (const found of new Set(text.match(/\bNaN\b|\bundefined\b|\{\{\w+\}\}|\btrace\.[a-z_.]+/g))) add(`“${found}” in the window of the step`);
        await cases.scrollIntoViewIfNeeded();
        await shot(page, `steps-${language}-evidence`);
        console.error(`${language}: ${text.slice(0, 1500)}`);
      } catch (error) {
        add(String(error.message ?? error));
        await shot(page, `steps-${language}-problem`);
      } finally {
        await guest.close();
      }
    }
    return out;
  },
};

/** What a beginner does first (T1333), in Turkish. */
TRY.beginner = async (browser, site) => {
  const tr = (key) => say(key, "tr");
  const guest = await visitor(browser, site, { locale: "tr-TR" });
  const { page, at, add } = guest;
  const out = {};
  try {
    at.name = "beginner";
    page.setDefaultTimeout(8000);
    await page.getByRole("combobox").filter({ has: page.getByRole("option", { name: "Türkçe" }) }).selectOption("tr");
    await engineReady(page);
    await open(page, example("flash-drum").title, "tr");
    // Clear the operating condition while leaving every alternative available.
    await page.getByRole("complementary", { name: tr("explorer.title") }).getByRole("button", { name: /F-101 Flash drum$/ }).click();
    const panel = page.getByRole("complementary", { name: `${tr("flowsheet.unit")} F-101` });
    const temperature = panel.getByRole("textbox", { name: tr("flowsheet.specs.temperature"), exact: true });
    await temperature.fill("");
    await temperature.press("Enter");
    const state = page.getByTestId("run-state");
    await page.getByRole("button", { name: tr("actions.run"), exact: true }).click();
    await page.waitForFunction(() => window.trial.answers.some((a) => a.name === "simulate"));
    await page.waitForTimeout(300);
    out.state = await state.innerText();
    if (out.state !== tr("status_bar.not_solved")) add(`the state says “${out.state}” although an input is missing`);
    out.message = (await page.getByRole("region", { name: tr("dock.label") }).innerText()).match(/F-101:[^\n]*/)?.[0];
    if (!out.message || /_/.test(out.message)) add(`the message is “${out.message}”`);
    await page.getByRole("button", { name: tr("command.next"), exact: true }).click();
    await page.waitForTimeout(400);
    const focused = await page.evaluate(() => document.activeElement?.getAttribute("data-field"));
    if (focused !== "temperature") add(`the cursor is in “${focused}”, not in the first way to give the missing condition`);
    // Units added by click on an empty sheet.
    await page.getByRole("button", { name: tr("documents.new"), exact: true }).click();
    const palette = page.getByRole("complementary", { name: tr("flowsheet.palette") });
    for (const unit of ["feed", "mixer", "flash", "product"]) await palette.getByRole("button", { name: tr(`units.${unit}`), exact: true }).click();
    await page.waitForTimeout(500);
    const boxes = await page.locator(".react-flow__node").evaluateAll((all) => all.map((n) => n.getBoundingClientRect()).map(({ x, y, width, height }) => ({ x, y, width, height })));
    if (boxes.length !== 4) add(`${boxes.length} units on the sheet instead of 4`);
    boxes.forEach((a, i) => boxes.slice(i + 1).forEach((b) => { if (Math.abs(a.x - b.x) < 60 && Math.abs(a.y - b.y) < 60) add("two units added by click lie on each other"); }));
    out.units = boxes.length;
  } catch (error) {
    add(String(error.message ?? error));
  } finally {
    await guest.close();
  }
  return out;
};

TRY.sequences = async (browser, site) => {
  const q = (value, unit) => ({ value, unit });
  const cas = { pentane: "109-66-0", hexane: "110-54-3", octane: "111-65-9" }, names = Object.keys(cas);
  const feed = { format: "opd-flowsheet", version: "0.1", name: "Alkanes", thermo: { package: "PR" }, components: names.map((id) => ({ id, name: id, cas: cas[id] })),
    units: [{ id: "FEED-1", type: "feed" }, { id: "PROD-1", type: "product" }],
    streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "PROD-1", port: "in" },
      state: { vapor_fraction: q(0, "1"), pressure: q(2e5, "Pa"), molar_flow: q(100, "mol/s"), mole_fractions: { pentane: 0.4, hexane: 0.3, octane: 0.3 } } }],
    layout: { "FEED-1": { x: 0, y: 0 }, "PROD-1": { x: 200, y: 0 } } };
  const phone = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true };
  const out = {};
  await Promise.all([["computer", "en", {}], ["phone", "tr", phone]].map(async ([device, language, settings]) => {
    const guest = await visitor(browser, site, { acceptDownloads: true, locale: language === "tr" ? "tr-TR" : "en-US", ...settings });
    const { page, at, add } = guest;
    const load = (text) => page.locator('input[type="file"][accept*="json"]').first().setInputFiles({ name: "feed.opd.json", mimeType: "application/json", buffer: Buffer.from(text) });
    const r = (out[`${device}, ${language}`] = {});
    try {
      at.name = `sequences, ${device}`;
      await page.evaluate((l) => localStorage.setItem("opd.language", l), language);
      await page.reload();
      await engineReady(page);
      const skip = page.getByRole("button", { name: say("tour.skip", language), exact: true });
      if (await skip.isVisible()) await skip.click();
      await load(JSON.stringify(feed));
      await page.locator(".react-flow__node").filter({ hasText: "PROD-1" }).waitFor(); // opening a file shows its drawing
      await page.evaluate(() => { location.hash = "#/analysis"; });
      const list = page.locator("main select").first();
      if (device === "phone") await list.selectOption({ label: say("analysis.sequences.title", language) });
      else await tools(page, language).filter({ hasText: say("analysis.sequences.title", language) }).first().click();
      const targets = page.getByRole("textbox", { name: new RegExp(`(${say("analysis.sequences.purity", language)}|${say("analysis.sequences.recovery", language)})$`) });
      await targets.first().waitFor();
      for (const cell of await targets.all()) { await cell.fill(language === "tr" ? "0,95" : "0.95"); await cell.press("Tab"); }
      const started = Date.now();
      await page.getByRole("button", { name: say("analysis.sequences.compare", language), exact: true }).click();
      // The last step is over when the search is offered.
      await page.getByRole("region", { name: say("analysis.sequences.improve", language) }).waitFor({ timeout: 600_000 });
      r.seconds = (Date.now() - started) / 1000;
      const cards = page.getByRole("article");
      r.cards = (await cards.allInnerTexts()).map((text) => text.replace(/\s*\n\s*/g, " | ").slice(0, 700));
      await wrongText(page, add, "comparison");
      const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      if (wide > 0) add(`the comparison is ${wide} px wider than the screen`);
      const { comparison, report } = await page.evaluate(() => window.trial.answers.filter((a) => a.name === "sequence_report").at(-1).result);
      r.verdicts = report.candidates.map((c) => `${c.structure}: ${c.status}, ${c.reasons.map((x) => x.code).join(" + ")}`);
      const best = comparison.candidates.find((c) => c.id === report.candidates[0].id);
      if (report.candidates[0].status !== "accepted" || best.rigorous.status !== "solved" || comparison.origin !== "calculated") add(`no accepted sequence: ${r.verdicts.join("; ")}`);

      const card = page.getByRole("article", { name: best.structure, exact: true });
      const download = page.waitForEvent("download");
      await card.getByRole("button", { name: say("file.save", language), exact: true }).click();
      const saved = readFileSync(await (await download).path(), "utf8");
      const apart = async () => {
        const { converged, results } = await solve(page, language);
        if (!converged) add("the opened sequence does not converge");
        return Math.max(...best.rigorous.products.map((p) => Math.abs(results.streams[p.stream].mole_fractions[p.component] - p.purity.value)));
      };
      await card.getByRole("button", { name: say("analysis.sequences.open", language), exact: true }).click();
      await page.locator(".react-flow__node").first().waitFor();
      r.units = await page.locator(".react-flow__node").count();
      r.opened = await apart();
      await load(saved);
      await page.waitForTimeout(1000);
      r.reopened = await apart();
      if (!(Math.max(r.opened, r.reopened) < 1e-6)) add(`other purities than in the comparison: ${r.opened}, ${r.reopened}`);
    } catch (error) {
      add(String(error.message ?? error));
    } finally {
      await guest.close();
    }
  }));
  return out;
};

const tools = (page, language = "en") => page.getByRole("navigation", { name: say("analysis.tools_label", language) }).getByRole("button");

/** Presses the button of a tool with everything else as it stands. */
async function tryTool(page, key, add) {
  const main = page.locator("main");
  await quiet(page);
  if (NO_BUTTON.includes(key)) return { state: "opened" };
  if (key === "lessons") await main.getByRole("radio").first().check();
  if (key === "processes") await main.getByRole("combobox").first().selectOption({ label: example("benzene-toluene-column").title });
  if (key === "profiles") await main.getByRole("checkbox").first().check({ timeout: 2000 }).catch(() => {});
  const button = BUTTONS[key] ? main.getByRole("button", { name: say(BUTTONS[key]), exact: true }) : main.locator("form button[type=submit]").first();
  if (!(await button.count())) return { state: "no button" };
  if (await button.isDisabled()) return { state: "blocked", why: (await main.locator("form > p:has(+ button[type=submit])").allInnerTexts())[0] ?? "" };
  const started = Date.now();
  const answers = await answersTo(page, () => button.click(), key === "validation" ? 600_000 : 180_000);
  await page.waitForTimeout(100);
  for (const alert of await main.getByRole("alert").allInnerTexts()) add(`message: ${alert}`);
  const refused = answers.filter((a) => a.error || a.result?.ok === false || a.result?.converged === false);
  for (const a of answers) if (a.error) add(`engine: ${a.error.trim().split("\n").at(-1)}`);
  for (const a of answers) if (a.result?.status === "fail") add(`a published case is outside its limits: ${JSON.stringify(a.result.rows?.filter((r) => r.status === "fail")).slice(0, 300)}`);
  const errors = answers.flatMap((a) => messages(a.result?.issues, "error"));
  // The first messages on the screen, in words.
  const why = refused.length === answers.length ? (await main.locator("section[aria-live] li").allInnerTexts()).slice(0, 2).join("; ") : undefined;
  return { state: refused.length === answers.length ? "refused" : "calculated", seconds: (Date.now() - started) / 1000, why, errors, warnings: answers.flatMap((a) => messages(a.result?.issues, "warning")),
    answers: answers.map((a) => ({ name: a.name, error: a.error, result: a.result?.document ? short(a.result) : a.result })) };
}

/** Every number that moved, with the relative difference; anything else that differs counts as infinite. */
function differences(old, now, place = "") {
  if (typeof old === "number" && typeof now === "number") return old === now ? [] : [{ by: Math.abs(now - old) / Math.max(Math.abs(old), Math.abs(now)), place: `${place}: ${old} → ${now}` }];
  if (old && now && typeof old === "object" && typeof now === "object") {
    return [...new Set([...Object.keys(old), ...Object.keys(now)])].flatMap((key) => (key === "ms" || key === "seconds" ? [] : differences(old[key], now[key], `${place}/${key}`)));
  }
  return old === now ? [] : [{ by: Infinity, place: `${place}: ${JSON.stringify(old)?.slice(0, 80)} → ${JSON.stringify(now)?.slice(0, 80)}` }];
}

async function siteOf(target, name) {
  return /^https?:/.test(target) ? { name, url: target, close() {} } : { name, ...(await serve(resolve(target))) };
}

const sites = [await siteOf(positionals[0] ?? LIVE, "site"), ...(options.before ? [await siteOf(options.before, "before")] : [])];
const browser = await chromium.launch({ executablePath: process.env.E2E_CHROME });
const found = {};
for (const site of sites) {
  found[site.name] = {};
  for (const part of parts) {
    const started = Date.now();
    found[site.name][part] = await TRY[part](browser, site);
    console.error(`${site.name}: ${part}, ${((Date.now() - started) / 1000).toFixed(0)} s`);
  }
}
await browser.close();
sites.forEach((site) => site.close());
if (options.save) writeFileSync(options.save, JSON.stringify(found));

const { site: now, before: old } = found;
const tolerance = Number(options.tolerance);
/** The last columns of a row: how far the answer is from the one before. */
const beside = (part, key) => {
  if (!old) return "";
  if (!old[part]?.[key]) return " not there |";
  const moved = differences(old[part][key], now[part][key]).filter((d) => d.by > tolerance).sort((a, b) => b.by - a.by);
  if (moved.length) details.push(`- ${part}, ${key}: ${moved.length} numbers or texts\n${moved.slice(0, 8).map((d) => `  - ${d.by.toExponential(1)} ${d.place}`).join("\n")}`);
  return ` ${moved.length ? `${moved.length}, largest ${moved[0].by.toExponential(1)}` : "same"} |`;
};
const details = [];
const more = old ? " Against before |" : "", line = old ? "---|" : "";

console.log(`Tried: ${positionals[0] ?? LIVE}${options.before ? `, beside ${options.before}` : ""}\n`);
if (now.examples) {
  console.log(`## Examples\n\n| Example | Converged | Engine, s | Errors | Warnings |${more}\n|---|---|---:|---|---|${line}`);
  for (const [id, r] of Object.entries(now.examples).sort()) console.log(`| ${id} | ${r.converged ? "yes" : "NO"} | ${(r.ms / 1000).toFixed(1)} | ${messages(r.issues, "error").join(", ")} | ${messages(r.issues, "warning").join(", ")} |${beside("examples", id)}`);
}
if (now.reboiler) {
  console.log(`\n## Reboilers, inputs as they stand\n\n| Kind | Duty, kW |${old ? " Before, kW |" : ""}${more}\n|---|---:|${old ? "---:|" : ""}${line}`);
  const duty = (r) => { const w = r?.answers[0].result?.values?.available_duty?.value; return w === undefined ? "–" : (w / 1000).toFixed(1); };
  for (const [kind, r] of Object.entries(now.reboiler)) console.log(`| ${kind} | ${duty(r)} |${old ? ` ${duty(old.reboiler[kind])} |` : ""}${beside("reboiler", kind)}`);
}
if (now.tools) {
  const all = Object.entries(now.tools);
  const count = (state) => all.filter(([, r]) => r.state === state).length;
  console.log(`\n## Tools of the Analysis page\n\n${[...new Set(all.map(([, r]) => r.state))].map((s) => `${count(s)} ${s}`).join(", ")} of ${all.length}\n\n| Tool | Flowsheet | State | Seconds | Messages |${more}\n|---|---|---|---:|---|${line}`);
  for (const [key, r] of all) console.log(`| ${key} | ${r.base} | ${r.state} | ${r.seconds?.toFixed(1) ?? ""} | ${[...new Set([r.why ?? "", ...(r.errors ?? []), ...(r.warnings ?? [])])].filter(Boolean).join(", ")} |${beside("tools", key)}`);
}
for (const part of ["offline", "phone", "languages", "further", "steps"]) if (now[part]) console.log(`\n${part}: ${Object.entries(now[part]).map(([key, r]) => `${key} ${r.converged ? "solved" : "NOT SOLVED"}`).join(", ") || "stopped"}`);
for (const [where, r] of Object.entries(now.sequences ?? {})) console.log(`\n## Distillation sequences, ${where}\n\n${r.seconds?.toFixed(0) ?? "–"} s to costs and verdicts; purities differ by ${r.opened?.toExponential(1) ?? "–"} opened (${r.units ?? 0} units) and ${r.reopened?.toExponential(1) ?? "–"} from the saved file\n\n${[...(r.verdicts ?? []), ...(r.cards ?? [])].map((t) => `- ${t}`).join("\n")}`);
if (now.advice) {
  console.log("\n## Advice\n\n| Example | Advice | Answer | Yearly cost, USD | Running cost, USD | Payback, years | Seconds | Copy run again, largest difference |\n|---|---|---|---:|---:|---:|---:|---:|");
  const money = (f) => (f?.difference === null || !f ? "–" : f.difference.toFixed(2));
  for (const [id, r] of Object.entries(now.advice).sort()) for (const a of r.tries) console.log(`| ${id} | ${a.id} | ${a.outcome} | ${money(a.figures?.annual_cost)} | ${money(a.figures?.running_cost)} | ${a.payback?.toFixed(4) ?? "–"} | ${a.seconds.toFixed(0)} | ${a.reopened?.toExponential(1) ?? "–"} |`);
}
if (now.beginner) console.log(`\nbeginner: ${now.beginner.state}; ${now.beginner.message}; ${now.beginner.units} units by click`);
if (details.length) console.log(`\n## Against before, beyond ${tolerance}\n\n${details.join("\n")}`);
console.log(`\n## Problems\n\n${[...new Set(problems.map((p) => `- ${p.site}, ${p.at}: ${p.text}`))].join("\n") || "none"}`);
process.exit(problems.some((p) => p.site === "site") ? 1 : 0);
