import { strFromU8, unzipSync } from "fflate";
import { afterEach, describe, expect, it, vi } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import type { ChartBook, SavedChart } from "@/results/chartSource";
import type { RunResults, Success, useRun } from "@/state/RunProvider";
import type { RunIdentity } from "@/state/runIdentity";
import { DEFAULT_WORKSPACE } from "@/state/workspace";
import { conversion, kindOf } from "@/units/units";
import { publishReport } from "./export";
import { reportRun } from "./parts";
import * as render from "./render";
import { freezeReport, reportScope } from "./scoped";
import { STARTS, type ReportDesign, type SectionKey } from "./template";

const longLabel = "Çıkış_Şırnak_İşletme_Çözümü_CO₂_".repeat(6);
const doc: Flowsheet = { ...emptyFlowsheet("Isı ve güç"),
  components: [{ id: "water", name: "Su", formula: "H₂O" }],
  units: [{ id: "F", type: "feed" }, { id: "H", label: longLabel, type: "heater" }, { id: "P", type: "product" }],
  streams: Array.from({ length: 25 }, (_, i) => ({ id: `S-${i + 1}`, label: i === 24 ? longLabel : undefined,
    from: { unit: "H", port: "out" }, to: { unit: "P", port: "in" } })),
};
const q = (value: number, unit: string) => ({ value, unit });
// Fixture values exercise rendering and cannot establish calculation accuracy.
const results: RunResults = { converged: true, engine: "reference", engine_version: "fixture",
  streams: Object.fromEntries(doc.streams.map((stream, i) => [stream.id, {
    temperature: q(273.15 + i + 0.25, "K"), pressure: q(100_000, "Pa"), molar_flow: q(i, "mol/s"),
    vapor_fraction: q(0, "1"), mole_fractions: { water: 1 },
  }])),
  units: { H: { duty: q(-124875.5, "W") } },
  profiles: { H: { axis: { name: "stage", unit: "1", values: [1, 2, 3] }, series: { temperature: { unit: "K", values: [320, 330, 340] } } } },
};
const date = "2026-12-30T11:00:00Z";
const full: RunIdentity = { id: 9, revision: 1, document: "example", scope: "full", basis: "SI", method: doc.thermo.package,
  startedAt: date, finishedAt: date, state: "succeeded" };
const units = {
  set: "METRIC" as const, setSet: () => {},
  unit: (name: string) => conversion(kindOf(name), "METRIC").unit,
  digits: (name: string) => conversion(kindOf(name), "METRIC").digits,
  toDisplay: (name: string, v: number) => conversion(kindOf(name), "METRIC").toDisplay(v),
  fromDisplay: (name: string, v: number) => conversion(kindOf(name), "METRIC").fromDisplay(v),
};
const design = (...sections: SectionKey[]): ReportDesign => ({
  ...STARTS.own, sections: sections.map(key => ({ key, on: true })),
});

function fixture(input: Flowsheet, identity = full) {
  const success: Success = { doc: input, identity, results, issues: [], ms: 1, state: "done", converged: true };
  return { document: identity.document, identity, lastSuccess: success, snapshot: {
    full: identity.scope === "full" ? success : null, objects: results, display: results, displayDoc: input,
  } } as ReturnType<typeof useRun>;
}

async function freeze(input: Flowsheet, config: ReportDesign, lang: "tr" | "en", current = fixture(input)) {
  await i18n.changeLanguage(lang);
  const source = reportRun(input, current)!;
  return freezeReport({ source, current, design: config, scope: reportScope(input, source, config, { units: ["H"], streams: ["S-1", "S-25"] }),
    look: DEFAULT_WORKSPACE, t: i18n.getFixedT(lang), units, lang, client: null });
}

const parse = (html: string) => new DOMParser().parseFromString(html, "text/html");
const xml = (text: string) => new DOMParser().parseFromString(text, "application/xml");
const nodes = (el: Element | Document, local: string) => [...el.getElementsByTagNameNS("*", local)];
const cellText = (el: Element) => nodes(el, "t").map(t => t.textContent).join("");

afterEach(() => vi.restoreAllMocks());

describe("scoped report publication", () => {
  it.each([["en", "portrait", 7], ["tr", "landscape", 4]] as const)(
    "prints and writes the same 25 streams in %s, %s and %i column slices", async (lang, orientation, slices) => {
      const report = await freeze(doc, { ...design("units", "streams", "components", "materials", "issues"),
        page: orientation, margin: "narrow", project: "Şişe CO₂", author: "Işıl" }, lang);
      const preview = parse(report.html);
      expect(report.parts.map(p => p.key)).toEqual(["units", "streams", "components", "materials", "issues"]);
      expect(report.html).toContain(`size: A4 ${orientation}`);
      expect(report.html).toContain("counter(page)");
      expect(report.html).toContain("overflow-wrap: anywhere");
      expect(preview.body.textContent).toContain(longLabel);
      expect(preview.body.textContent).toContain("H₂O");
      expect(preview.body.textContent).toContain("Işıl");
      expect(preview.body.textContent).toContain(lang === "tr" ? "Sıcaklık" : "Temperature");
      expect(preview.body.textContent).toContain(lang === "tr" ? "24,25" : "24.25");
      expect(preview.body.textContent).toContain(lang === "tr" ? "-124,88" : "-124.88");
      expect(report.parts.find(p => p.key === "materials")?.blocks[0]).toMatchObject({ kind: "note",
        text: i18n.t("report_publish.unavailable") });

      const streamed = [...preview.querySelectorAll("section:nth-of-type(2) table")];
      expect(streamed).toHaveLength(slices);
      expect(preview.querySelectorAll(".page-break")).toHaveLength(slices - 1);
      expect(streamed.flatMap(table => [...table.querySelectorAll("th")].slice(2).map(th => th.textContent))).toEqual(doc.streams.map(s => s.id));
      expect(new Set(streamed.map(table => table.querySelector("th")?.textContent)).size).toBe(1);

      const print = vi.spyOn(render, "printHtml").mockImplementation(() => {});
      await publishReport("pdf", report, () => true, vi.fn());
      expect(print.mock.calls[0][0]).toBe(report.html);
      const files = unzipSync(new Uint8Array(await (await render.reportDocx(report.model, report.parts, lang, report.page)).arrayBuffer()));
      const word = xml(strFromU8(files["word/document.xml"]));
      const wordTables = nodes(word, "tbl").map(table => nodes(table, "tr").map(row => nodes(row, "tc").map(cellText)));
      const htmlTables = [...preview.querySelectorAll("table")].map(table =>
        [...table.querySelectorAll("tr")].map(row => [...row.cells].map(cell => cell.textContent)));
      expect(wordTables).toEqual(htmlTables);
      const sectionTitles = nodes(word, "p").filter(p => nodes(p, "pStyle").some(style => style.getAttribute("w:val") === "Heading1"));
      expect(sectionTitles.map(cellText)).toEqual([...preview.querySelectorAll("h2")].map(h => h.textContent));
      expect(nodes(word, "cantSplit").length).toBeGreaterThan(slices);
      expect(nodes(word, "tblHeader").filter(header => header.getAttribute("w:val") !== "false")).toHaveLength(htmlTables.length);
      expect(nodes(word, "pgSz")[0].getAttribute("w:w")).toBe(orientation === "portrait" ? "11906" : "16838");
      expect(strFromU8(files["word/footer1.xml"])).toContain("NUMPAGES");
    });

  it("refuses stale publication before and after loading the renderer", async () => {
    const report = await freeze(doc, design("streams"), "en");
    const print = vi.spyOn(render, "printHtml").mockImplementation(() => {});
    const stale = vi.fn();
    await publishReport("docx", report, () => false, stale);
    const eligible = vi.fn().mockReturnValueOnce(true).mockReturnValue(false);
    await publishReport("pdf", report, eligible, stale);
    expect(stale).toHaveBeenCalledTimes(2);
    expect(print).not.toHaveBeenCalled();
  });

  it("allows only calculated scope and carries the same equipment sheet blocks", async () => {
    const identity: RunIdentity = { ...full, scope: { units: ["H"], streams: ["S-1"], inlets: [], outlets: ["S-1"], recycles: [] } };
    const current = fixture(doc, identity);
    const report = await freeze(doc, { ...design("balance", "sheets", "streams", "issues"), units: "selected", streams: "selected" }, "en", current);
    const html = parse(report.html);
    expect(report.model.balance).toBeUndefined();
    expect(report.model.meta.flat()).toContain("Selected scope · Units H · Streams S-1");
    expect(report.model.streams.head).toEqual(["Stream", "Unit", "S-1"]);
    expect(report.html).not.toContain("S-25");
    expect(report.parts[0].blocks).toEqual([{ kind: "note", text: i18n.t("scope.preview") }]);
    expect(html.body.textContent).toContain(longLabel);
    expect(html.body.textContent).toContain("-124.88");
    expect(reportRun({ ...doc, streams: doc.streams.slice(1) }, current)).toBeNull();
  });

  it("freezes a pinned chart, a live chart and a missing-source explanation", async () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    const chart = (id: string, name: string, unitId: string): SavedChart =>
      ({ id, name, source: { kind: "profile", unitId }, x: "@axis", y: ["temperature"], units: "METRIC", report: true });
    const charts: ChartBook = { version: 1, definitions: [chart("chart-pin", "Pinned profile", "removed"),
      chart("chart-live", "Live profile", "H"), chart("chart-gone", "Missing profile", "gone")],
      pinned: { "chart-pin": { run: { id: 4, document: "example", date: "2026-12-12T10:00:00Z" },
        fields: [{ key: "@axis", label: "Stage", kind: "stage", unit: "1", values: [1, 2] },
          { key: "temperature", label: "Temperature", kind: "temperature", unit: "°C", values: [10, 20] }] } },
    };
    const report = await freeze({ ...doc, drawing: { charts } } as Flowsheet, design("charts"), "en");
    const html = parse(report.html);
    expect(html.querySelectorAll(".fig > svg")).toHaveLength(2);
    expect(html.body.textContent).toContain("Pinned chart · Run #4");
    expect(html.body.textContent).toContain("Live chart · Run #9");
    expect(html.body.textContent).toContain("Source unavailable (gone)");
    expect(report.html).not.toContain("var(--opd-series");
  });
});
