import { Blob as NodeBlob } from "node:buffer";
import { spawnSync } from "node:child_process";
import { resolve } from "node:path";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "@/i18n";
import { plain } from "@/i18n/scripts";
import { emptyFlowsheet, type Quantity } from "@/opd/types";
import { balanceLimits } from "@/state/balanceLimits";
import type { RunIdentity } from "@/state/runIdentity";
import { selectionCsv } from "./csv";
import { chartRows, chartSheets } from "./chartFiles";
import type { ChartField, ChartValues } from "./chartSource";
import { displaySegments, lineSegments } from "@/analysis/charts";
import { fieldsFor, initialView, tableMatrix, tableSelection } from "./tableSelection";
import { resultsWorkbook, workbookSheets, type FullSnapshot } from "./workbook";
import { sheetNames, writeWorkbook } from "./xlsx";

const q = (value: number, unit: string): Quantity => ({ value, unit });
const identity: RunIdentity = { scope: "full", id: 17, document: "case", revision: 3, state: "succeeded",
  method: "PR", basis: "SI", startedAt: "2026-12-30T09:01:26Z", finishedAt: "2026-12-30T09:01:27Z" };
const id = '=Çıkış; "İ"\n2';
const processName = "=İşlem & ölçüm";
const negative = -1234.5678901234567;
const temperature = 310.1234567890123;
const stream = { temperature: q(temperature, "K"), molar_flow: q(2, "mol/s"),
  vapor_fraction: q(0, "1"), mole_fractions: { w: 1 }, mass_flow: q(2, "kg/s") };
const full: FullSnapshot = {
  identity,
  doc: { ...emptyFlowsheet(processName), components: [{ id: "w", name: "Su" }],
    streams: [id, "Other"].map(id => ({ id, label: "@etiket", from: { unit: "H", port: "out" }, to: { unit: "P", port: "in" } })),
    units: [{ id: "H", type: "heater" }],
    economics: { currency: "TRY", annual_opex: 100 },
  },
  results: {
    engine: "reference", engine_version: "reference 1", converged: true,
    streams: { [id]: stream, Other: { ...stream, temperature: q(299.12, "K") } },
    units: { H: { duty: q(negative, "W"), area: q(12.5, "m2") } },
    balance: {
      overall: { mass_in: q(2, "kg/s"), mass_out: q(2, "kg/s"), mass_error: q(0, "1"),
        enthalpy_in: q(100, "W"), enthalpy_out: q(negative + 100, "W"), heat: q(negative, "W"),
        work: q(0, "W"), energy_error: q(-1e-12, "1") },
      units: { H: { heat: q(negative, "W"), work: q(0, "W") } },
      components: { w: { in: q(2, "mol/s"), out: q(2, "mol/s"), generated: q(0, "mol/s") } },
    },
    profiles: { H: { axis: { name: "stage", unit: "1", values: [1, 2] },
      series: { temperature: { unit: "K", values: [temperature] } } } },
  },
  issues: [{ severity: "warning", code: "W", message_key: "test_warning", target: { kind: "unit", id: "H" }, params: {} }],
};
balanceLimits.set(full.results.balance!, { mass: 0.0001, energy: 0.001 });
beforeEach(() => vi.stubGlobal("Blob", NodeBlob));
afterEach(() => vi.unstubAllGlobals());

it("omits empty sheets and rejects invalid worksheet dimensions and mismatched selections", async () => {
  await i18n.changeLanguage("en");
  const minimal = { ...full, issues: [], results: { ...full.results, units: {}, streams: {},
    balance: undefined, profiles: undefined }, doc: { ...full.doc, economics: undefined } };
  expect(workbookSheets(minimal, i18n.t, "SI", "en").map(s => s.name)).toEqual(["Overview"]);
  const oversized = { name: "Data", headers: Array.from({ length: 16385 }, () => "h"), rows: [] };
  await expect(writeWorkbook([oversized])).rejects.toThrow("worksheet dimensions");
  const view = initialView("units", full.results, "SI");
  const table = tableSelection(full.doc, full.results, { ...identity, id: 18 }, view, fieldsFor(full.doc, full.results, view, i18n.t));
  expect(() => resultsWorkbook(full, i18n.t, "SI", "en", { table, corner: "Unit" })).toThrow("Mismatched run");
});

it("round-trips V07/V08 with openpyxl and Python's CSV reader", async context => {
  const script = resolve("src/results/read_workbook.py");
  const python = process.env.OPD_WORKBOOK_PYTHON ?? "python";
  const cases = [];
  const base64 = async (blob: Blob) => Buffer.from(await blob.arrayBuffer()).toString("base64");
  const matrices = (sheets: ReturnType<typeof workbookSheets>) => Object.fromEntries(
    sheets.map(({ name, headers, rows }) => [name, [headers, ...rows].map(row =>
      row.map(value => typeof value === "string" ? plain(value) : value))]),
  );
  for (const lang of ["en", "tr"] as const) {
    await i18n.changeLanguage(lang);
    const tr = lang === "tr";
    for (const set of ["SI", "METRIC"] as const) {
      const metric = set === "METRIC";
      const name = lang + "/" + set;
      const displayT = metric ? temperature - 273.15 : temperature;
      const displayQ = metric ? negative * 1e-3 : negative;
      const tUnit = metric ? "°C" : "K";
      const power = metric ? "kW" : "W";
      const scope = tr ? "Tüm akış şeması" : "Whole flowsheet";
      const property = tr ? "Sıcaklık" : "Temperature";
      cases.push({ name, xlsx: await base64(await resultsWorkbook(full, i18n.t, set, lang)),
        matrices: matrices(workbookSheets(full, i18n.t, set, lang)), sheets: {
        Overview: { B2: processName, B3: identity.finishedAt, B4: 17, B5: scope, B7: set },
        Streams: { A2: id, B2: "@etiket", D2: property, E2: displayT, F2: tUnit, E3: null },
        "Stream Matrix": { C1: id, D1: "Other", A2: property, B2: tUnit, C2: displayT, D2: metric ? 299.12 - 273.15 : 299.12,
          C3: null, C5: 0, C7: 1, C8: metric ? 7.2 : 2, C9: null },
        Composition: { A2: id, C2: "Su", E2: 1 },
        Phases: { A2: id, D2: 0 },
        Equipment: { A2: "H", E2: displayQ, F2: power },
        Sizing: { E2: 12.5 },
        "Material Balance": { A2: scope, D4: 0, D8: null, D9: 0.0001 },
        "Energy Balance": { A2: scope, D4: displayQ, D5: 0, D6: -1e-12, D11: i18n.t("assignment.missing"), D12: 0.001 },
        Utilities: { C2: displayQ, D2: power, C3: 0 },
        Economics: { B2: "TRY", B3: 100, C3: "TRY" },
        Profiles: { C2: 1, F2: displayT, G2: tUnit, F3: null },
        Diagnostics: { B2: "W", D2: "H" },
      } });

      const view = { ...initialView("streams", full.results, set), fields: ["temperature", "vapor_fraction"],
        filter: "çıkış", transpose: true };
      const corner = tr ? "Akım" : "Stream";
      const table = tableSelection(full.doc, full.results, identity, view, fieldsFor(full.doc, full.results, view, i18n.t));
      expect(table.reason).toBeNull();
      const custom = tr ? "Özel tablo" : "Custom table";
      cases.push({ name: name + " selected", lang, table: custom,
        csv: selectionCsv(tableMatrix(table, corner), lang),
        xlsx: await base64(await resultsWorkbook(full, i18n.t, set, lang, { table, corner })),
        matrices: matrices(workbookSheets(full, i18n.t, set, lang, { table, corner })),
        sheets: { Overview: { B4: 17, B5: scope, B7: set },
          [custom]: { A1: corner, B1: id, A2: property + " [" + tUnit + "]", B2: displayT, B3: 0 },
          Diagnostics: { B2: "W" },
        } });
    }
  }
  const long = "Ölçüm".repeat(10);
  const special = [long + "/?*", long.toUpperCase() + ":[]", "History", "'\u0000'"].map(name => ({
    name, headers: ["=1+1", "zero", "blank", "negative"], rows: [["@İç", 0, null, negative]],
  }));
  const names = sheetNames(special);
  expect(names).toEqual([long.slice(0, 31), long.toUpperCase().slice(0, 27) + " (2)", "History (2)", "Sheet"]);
  cases.push({ name: "V08", lang: "tr", table: names[0],
    csv: selectionCsv([special[0].headers, ...special[0].rows], "tr"),
    xlsx: await base64(await writeWorkbook(special)),
    sheets: Object.fromEntries(names.map(name => [name, { A1: "=1+1", A2: "@İç", B2: 0, C2: null, D2: negative }])) });
  const indices = Array.from({ length: 1300 }, (_, i) => i + 1);
  const x: ChartField = { key: "x", label: "Stage", kind: "stage", unit: "", values: indices };
  const y: ChartField = { key: "y", label: "=Measurement", kind: "temperature", unit: "°C",
    values: indices.map(i => i === 2 ? null : i === 3 ? 0 : negative) };
  const y2: ChartField = { key: "other", label: "Bileşim", kind: "fraction", unit: "1", values: indices.map(() => 1) };
  const values: ChartValues = { run: { id: 17, document: "case", date: identity.finishedAt! }, fields: [x, y, y2] };
  const segments = displaySegments(lineSegments(x.values, y.values));
  expect(segments).toHaveLength(2);
  expect(segments.flat().length).toBeLessThan(indices.length);
  const sheets = chartSheets(values, { source: { kind: "profile", unitId: "T-1" }, units: "METRIC",
    x: "x", y: ["y"], y2: ["other"], format: { x: { log: true, min: 1, max: 1300 } } },
  { title: long, x: "Stage", y: "Temperature [°C]", right: "Mole fraction" }, x, [y, y2], i18n.t, true);
  const chartData = chartRows(values, i18n.t);
  cases.push({ name: "V06/V07/V08/V12 chart", lang: "tr", table: "Chart Data",
    csv: selectionCsv([chartData.headers, ...chartData.rows], "tr"),
    xlsx: await base64(await writeWorkbook(sheets)), matrices: matrices(sheets),
    chart: [
      ["'Chart Data'!$A$2:$A$1301", "'Chart Data'!$B$2:$B$1301", "'Chart Data'!$B$1"],
      ["'Chart Data'!$A$2:$A$1301", "'Chart Data'!$C$2:$C$1301", "'Chart Data'!$C$1"],
    ],
    sheets: { Chart: { B2: long, B3: 17, B4: identity.finishedAt },
      "Chart Data": { B1: "=Measurement [°C]", A1301: 1300, B2: negative, B3: null, B4: 0, C1301: 1, D2: 17 } },
  });
  const read = spawnSync(python, [script], { input: JSON.stringify(cases), encoding: "utf8" });
  // Without a chosen interpreter the check is optional. CI sets one, so there it must run.
  if (!process.env.OPD_WORKBOOK_PYTHON && (read.status === 77 || read.error)) {
    context.skip("Python with openpyxl is unavailable");
  }
  expect(read.error).toBeUndefined();
  expect(read.status, read.stderr).toBe(0);
  expect(read.stdout).toContain("openpyxl checked 10 workbooks");
});
