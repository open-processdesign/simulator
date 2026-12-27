import { beforeEach, expect, it } from "vitest";
import i18n from "@/i18n";
import type { CaseMatch, Evidences, MatchItem, OriginLine } from "@/evidence/types";
import { evidenceWords } from "@/evidence/words";
import type { RunResults } from "@/state/RunProvider";
import { conversion, kindOf } from "@/units/units";
import { evidencePart } from "./evidence";
import type { ReportModel, Units } from "./model";
import { availableParts } from "./parts";
import { reportDocx, reportHtml } from "./render";
import { emptyFlowsheet } from "@/opd/types";

const units: Units = {
  unit: (n) => conversion(kindOf(n), "METRIC").unit, digits: (n) => conversion(kindOf(n), "METRIC").digits, toDisplay: (n, v) => conversion(kindOf(n), "METRIC").toDisplay(v),
};
const results = { engine: "reference", engine_version: "1", converged: true, units: {}, streams: {},
  balance: { overall: { mass_error: { value: 1.2e-6, unit: "1" }, energy_error: { value: -3e-5, unit: "1" } }, components: {}, units: {} } } as unknown as RunResults;
const measured: CaseMatch = { case: "a", title: { en: "Measured drum", tr: "Ölçülen tambur" }, evidence: "experiment", source: { text: "A. Author (2001)", url: "https://doi.org/10.1/x" }, units: [], methods: ["PR"],
  points: 5, compared: ["y"], own: false, unknown: [], differences: [{ what: "temperature", here: [373.15, 383.15], case: [303.15, 353.15] }] };
const program: CaseMatch = { ...measured, case: "b", title: { en: "Another program", tr: "Başka program" }, evidence: "simulator", source: { text: "B. Author (1999)" }, differences: [] };
const item: MatchItem = { subject: "unit", unit: "F-101", label: null, type: "flash", phases: [], method: "PR", components: {}, verdict: "partly",
  cases: [measured, program, { ...program, case: "c" }], without_case: [], other_methods: [], pairs: [] };
const evidence: Evidences = {
  items: [item, { ...item, unit: "F-102", cases: [program] }, { ...item, unit: "R-1", type: "conversion_reactor", verdict: "none", cases: [], without_case: ["Styrene"] }],
  counts: { unit: { covered: 0, partly: 2, none: 1 }, equilibrium: { covered: 0, partly: 0, none: 0 } },
  lines: [{ kind: "pair", name: "kij", components: ["a", "b"], names: ["Benzene", "Toluene"], enters: "balance", origin: "data", source: "NIST <1>", range: [333.15, 391.15], used: [365.15, 420.15],
    beyond: { below: 0, above: 29 }, values: [["kij", -0.002]], unit: "", above_critical: false, units: [] } satisfies OriginLine] };
const head: ReportModel = { title: "Drum", meta: [], disclaimer: "" } as unknown as ReportModel;

beforeEach(async () => { await i18n.changeLanguage("en"); });

it.each(["en", "tr"])("prints the sentences of the screen, their limits and the sources (T1405, %s)", async (lang) => {
  await i18n.changeLanguage(lang);
  const part = evidencePart({ evidence }, results, true, i18n.t, units, lang);
  const html = reportHtml(head, [part], lang);
  for (const line of evidenceWords(i18n.t, units, lang).lines(evidence, results)) expect(html).toContain(`<li>${line.title}: ${line.text}</li>`);
  expect(html).toContain(i18n.t("evidence.panel.no_score"));
  expect(html).not.toMatch(/evidence\.[a-z]+/);
  const bytes = new Uint8Array(await (await reportDocx(head, [part])).arrayBuffer());
  expect(String.fromCharCode(bytes[0], bytes[1])).toBe("PK");
});

it("names what is behind the lines, each source once", () => {
  const html = reportHtml(head, [evidencePart({ evidence }, results, true, i18n.t, units, "en")], "en");
  expect(html).toContain("<td>Measured drum (Measurement) [1]</td><td>Temperature: 100–110 °C here, 30–80 °C in the case</td>");
  expect(html).toContain("<td>Another program (Simulator) [2]</td><td>Same components and method, inside its conditions. (1 more)</td>");
  expect(html).toContain("<td>No evidence</td><td>–</td><td>No case contains Styrene.</td>");
  expect(html.match(/\[2\] B\. Author \(1999\)/g)).toHaveLength(1);
  expect(html).toContain("<li>[1] A. Author (2001) https://doi.org/10.1/x</li>");
  expect(html).toContain("NIST &lt;1&gt;</td><td>60–118 °C</td><td>92–147 °C</td>");
});

it("keeps the five lines and the limits in the short report, and says when there is no evidence", () => {
  const short = evidencePart({ evidence }, results, false, i18n.t, units, "en");
  expect(short.blocks.map((b) => b.kind)).toEqual(["list", "note"]);
  const failed = evidencePart({ error: "engine stopped" }, results, true, i18n.t, units, "en");
  expect(failed.blocks[0]).toMatchObject({ text: "The evidence could not be looked up: engine stopped" });
  expect(availableParts(emptyFlowsheet("x"), results)).toContain("evidence");
});
