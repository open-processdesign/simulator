import { beforeEach, describe, expect, it } from "vitest";
import i18n from "@/i18n";
import { DEFAULT_MARGINS } from "@/results/documents";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { conversion, kindOf } from "@/units/units";
import { flowsheetSvg } from "./figure";
import { advicePart } from "./advice";
import { evidencePart } from "./evidence";
import { buildReport, type Units } from "./model";
import { availableParts, designParts, inOrder, splitTable, standardParts } from "./parts";
import { reportDocx, reportHtml } from "./render";

const q = (value: number, unit: string) => ({ value, unit });
const doc: Flowsheet = {
  ...emptyFlowsheet("Flash drum"),
  components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }, { id: "toluene", name: "toluene", cas: "108-88-3" }],
  units: [{ id: "FEED", type: "feed" }, { id: "F-1", type: "flash", label: "Drum <1>" }, { id: "V", type: "product" }],
  streams: [
    { id: "S1", from: { unit: "FEED", port: "out" }, to: { unit: "F-1", port: "in" } },
    { id: "S2", from: { unit: "F-1", port: "vapor" }, to: { unit: "V", port: "in" } },
  ],
  layout: { FEED: { x: 0, y: 40 }, "F-1": { x: 200, y: 40 }, V: { x: 400, y: -60 } },
};
// Numbers below only exercise the layout of the report; real numbers come from the engine.
const results: RunResults = {
  engine: "reference", engine_version: "opd-reference 0.1 (thermo 0.6.1)", converged: true,
  streams: {
    S1: { temperature: q(350, "K"), pressure: q(101325, "Pa"), molar_flow: q(100, "mol/s"), vapor_fraction: q(0, "1"), mole_fractions: { benzene: 0.5, toluene: 0.5 } },
    S2: { temperature: q(368.15, "K"), pressure: q(101325, "Pa"), molar_flow: q(43.76, "mol/s"), vapor_fraction: q(1, "1"), mole_fractions: { benzene: 0.6211, toluene: 0.3789 } },
  },
  units: { "F-1": { duty: q(1653369, "W"), split_out1: q(0.3, "1") } },
};

const metric: Units = {
  unit: (n) => conversion(kindOf(n), "METRIC").unit,
  digits: (n) => conversion(kindOf(n), "METRIC").digits,
  toDisplay: (n, v) => conversion(kindOf(n), "METRIC").toDisplay(v),
};
const issue = { severity: "warning" as const, code: "missing_binary_parameter", message_key: "issues.missing_binary_parameter",
  target: { kind: "thermo" as const, id: null }, params: { i: "benzene", j: "toluene" } };

describe("report (T132)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); });

  it("collects the run in the current unit set and language", async () => {
    const m = buildReport(doc, results, [issue], i18n.t, metric, "en", new Date("2026-12-06T12:00:00Z"));
    expect(m.meta.find(([k]) => k === "Property method")?.[1]).toBe("Peng–Robinson");
    expect(m.meta.find(([k]) => k === "Engine")?.[1]).toBe("opd-reference 0.1 (thermo 0.6.1)");
    expect(m.streams.head).toEqual(["Stream", "Unit", "S1", "S2"]);
    expect(m.streams.rows.find((r) => r[0] === "Temperature")).toEqual(["Temperature", "°C", "76.85", "95.00"]);
    expect(m.streams.rows.find((r) => r[0] === "x benzene")?.slice(2)).toEqual(["0.5000", "0.6211"]);
    expect(m.units[0].table.rows[0]).toEqual(["Duty", "1,653.37", "kW"]);
    expect(m.issues).toEqual(["No binary parameter for benzene–toluene; using k_ij = 0."]);

    await i18n.changeLanguage("tr");
    const tr = buildReport(doc, results, [], i18n.t, metric, "tr");
    expect(tr.streams.rows.find((r) => r[0] === "Sıcaklık")?.[2]).toBe("76,85");
    expect(tr.labels.no_issues).toBe("Mesaj yok.");
  });

  it("draws every unit and stream, escaping labels", () => {
    const { svg, width, height } = flowsheetSvg(doc);
    expect(svg.startsWith("<svg")).toBe(true);
    expect(width).toBeGreaterThan(400);
    expect(height).toBeGreaterThan(100);
    for (const id of ["FEED", "F-1", "V", "S1", "S2"]) expect(svg).toContain(`>${id}<`);
    expect(svg).toContain("Drum &lt;1&gt;");
    expect(svg.match(/<polygon points="[^"]+" fill="#1F1D1A"/g)).toHaveLength(2); // one arrow per stream
  });

  it("renders printable HTML and a Word file", async () => {
    const m = buildReport(doc, results, [issue], i18n.t, metric, "en");
    const html = reportHtml(m, standardParts(m, flowsheetSvg(doc)), "en");
    expect(html).toContain("<title>Flash drum</title>");
    expect(html).toContain("@page { size: A4");
    expect(html).toContain("<td class=\"n\">1,653.37</td>");
    const blob = await reportDocx(m, standardParts(m, flowsheetSvg(doc)));
    const bytes = new Uint8Array(await blob.arrayBuffer());
    expect(String.fromCharCode(bytes[0], bytes[1])).toBe("PK"); // a .docx is a zip file
  });
});

describe("design report (T285)", () => {
  const full: Flowsheet = { ...doc,
    pid: { instruments: [{ id: "TI-101", variable: "T", function: "I", measures: { kind: "stream", id: "S1" }, place: "field" }], valves: [] } as unknown as Flowsheet["pid"],
    safety: { materials: [{ node: { kind: "unit", id: "F-1" }, part: "shell", material: "Example steel <A>", grade: "", corrosion_allowance: 0.003, design_temperature: 400,
      reference: { document: "Example standard", edition: "1", clause: "2.1", page: "" }, status: "checked" }] } as unknown as Flowsheet["safety"] };
  const traced: RunResults = { ...results, traces: { "F-1": { references: ["example source"], steps: [
    { key: "common.pressure_drop", values: { pressure: q(101325, "Pa") } },
    { key: "mixer.composition", table: { columns: [{ name: "molar_flow", unit: "mol/s" }], rows: [{ label: "benzene", values: [50] }] } }] } } };

  it("offers only the parts this process can fill", async () => {
    await i18n.changeLanguage("en");
    expect(availableParts(doc, results)).toEqual(["components", "flowsheet", "streams", "units", "evidence", "equipment", "lines", "advice", "issues"]);
    expect(availableParts(full, traced)).toEqual(expect.arrayContaining(["pid", "instruments", "materials", "calculations"]));
  });

  it("puts lists, materials and calculations in order, and leaves out what is not wanted", async () => {
    await i18n.changeLanguage("en");
    const m = buildReport(full, traced, [issue], i18n.t, metric, "en");
    const parts = [...standardParts(m, flowsheetSvg(full)), ...designParts(full, traced, DEFAULT_MARGINS, flowsheetSvg(full), i18n.t, metric, "en"), evidencePart({ error: "not solved here" }, traced, true, i18n.t, metric, "en"),
      advicePart({ error: "not solved here" }, { tried: {}, failed: {} }, [], i18n.t, metric, "en")];
    expect(inOrder(parts, availableParts(full, traced)).map((p) => p.key)).toEqual(availableParts(full, traced));
    const html = reportHtml(m, inOrder(parts, ["equipment", "instruments", "materials", "calculations"]), "en");
    expect(html).not.toContain("<h2>Stream table</h2>");
    expect(html).toContain('<section class="wide"><h2>Equipment list</h2>');
    expect(html).toContain("Drum &lt;1&gt;");
    expect(html).toContain("TI-101");
    expect(html).toContain("Example steel &lt;A&gt;");
    expect(html).toContain('<td class="n">126.85</td>'); // 400 K design temperature
    expect(html).toContain("P_out = P_in − ΔP");
    expect(html).toContain("Outlet pressure P_out = 1.013");
    expect(html).toContain("<li>example source</li>");
    const bytes = new Uint8Array(await (await reportDocx(m, inOrder(parts, availableParts(full, traced)))).arrayBuffer());
    expect(String.fromCharCode(bytes[0], bytes[1])).toBe("PK");
  });

  it("cuts a table that is wider than the page and repeats its first columns", () => {
    const table = { head: ["Stream", "Unit", "S1", "S2", "S3"], rows: [["T", "K", "1", "2", "3"]] };
    expect(splitTable(table, 2, 2)).toMatchObject([{ head: ["Stream", "Unit", "S1", "S2"], rows: [["T", "K", "1", "2"]] }, { head: ["Stream", "Unit", "S3"], rows: [["T", "K", "3"]] }]);
    expect(splitTable(table, 2, 3)).toEqual([table]);
  });
});
