import { expect, it } from "vitest";
import { emptyFlowsheet, hasAutomaticMethod, newFlowsheet, type Flowsheet } from "@/opd/types";
import { flowsheetReducer, type FlowsheetAction } from "./flowsheet";
import { historyReducer, startHistory } from "./history";
import { loadDraft, parseDocument, saveDraft } from "./persistence";
import { enteredPressure, methodSuggestion } from "./propertyMethod";

const ethanol = { name: "ethanol", cas: "64-17-5" };
const water = { name: "water", cas: "7732-18-5" };
const hydrogen = { name: "hydrogen", cas: "1333-74-0" };
const add = (doc: Flowsheet, component: typeof water) => flowsheetReducer(doc, { type: "add_component", ...component });
const pressure = (value: number) => ({ value, unit: "Pa" });
const automatic = { type: "choose_automatic_package" } as const;

it("chooses from component edits in new processes and leaves the method when there is no suggestion", () => {
  const blank = newFlowsheet("New");
  expect(hasAutomaticMethod(blank)).toBe(true);
  expect(methodSuggestion(blank)).toBeNull();
  const polar = add(add(blank, ethanol), water);
  expect(polar.thermo.package).toBe("NRTL");
  expect(hasAutomaticMethod(polar)).toBe(true);
  const hydrocarbons = add(add(blank, { name: "benzene", cas: "71-43-2" }), { name: "toluene", cas: "108-88-3" });
  expect(hydrocarbons.thermo.package).toBe("PR");
  const noWater = flowsheetReducer(polar, { type: "remove_component", id: "water" });
  const empty = flowsheetReducer(noWater, { type: "remove_component", id: "ethanol" });
  expect(methodSuggestion(empty)).toBeNull();
  expect(empty.thermo.package).toBe("NRTL");
});

it("keeps edits, automatic choices and manual overrides in the same history", () => {
  const blank = { ...newFlowsheet("Feed"), units: [{ id: "FEED-1", type: "feed" }] };
  let state = startHistory(blank);
  const edit = (action: FlowsheetAction, group: number) => {
    state = historyReducer(state, { type: "edit", action, group });
  };
  edit({ type: "add_feed_component", id: "FEED-1", component: ethanol }, 1);
  edit({ type: "add_feed_component", id: "FEED-1", component: water }, 1);
  expect(state.doc.thermo.package).toBe("NRTL");
  state = historyReducer(state, { type: "undo" });
  expect(state.doc).toBe(blank);
  state = historyReducer(state, { type: "redo" });
  expect(state.doc.components).toHaveLength(2);
  expect(state.doc.thermo.package).toBe("NRTL");
  edit({ type: "set_package", package: "NRTL" }, 2); // Explicitly choosing the same method still locks it.
  expect(hasAutomaticMethod(state.doc)).toBe(false);
  edit({ type: "set_package", package: "SRK" }, 3);
  edit({ type: "remove_component", id: "ethanol" }, 4);
  expect(state.doc.thermo.package).toBe("SRK");
  edit(automatic, 5);
  expect(state.doc.thermo.package).toBe("NRTL");
  expect(hasAutomaticMethod(state.doc)).toBe(true);
  state = historyReducer(state, { type: "undo" });
  expect(state.doc.thermo.package).toBe("SRK");
  expect(hasAutomaticMethod(state.doc)).toBe(false);
  expect(hasAutomaticMethod(historyReducer(state, { type: "redo" }).doc)).toBe(true);
});

it("uses the highest entered feed or equipment pressure and applies and clears suggested Henry components", () => {
  const doc = { ...newFlowsheet("Pressure"), units: [{ id: "FEED-1", type: "feed" }, { id: "P-1", type: "pump" }] };
  let current = add(add(doc, water), hydrogen);
  const setFeed = (value: number) => {
    current = flowsheetReducer(current, { type: "set_feed_state", id: "FEED-1", state: { pressure: pressure(value) } });
  };
  setFeed(101325);
  expect(current.thermo).toMatchObject({ package: "NRTL", henry_components: ["hydrogen"] });
  setFeed(1500000);
  expect(enteredPressure(current)).toBe(1500000);
  expect(current.thermo).toEqual({ package: "PR" });
  expect(methodSuggestion(current)?.warnings).toContain("polar_eos");
  setFeed(101325);
  current = flowsheetReducer(current, { type: "set_spec", id: "P-1", name: "pressure", quantity: pressure(1500000) });
  expect(current.thermo.package).toBe("PR");
  current = flowsheetReducer(current, { type: "set_spec", id: "P-1", name: "pressure_drop", quantity: pressure(1500000), exclusive: ["pressure"] });
  expect(current.thermo).toMatchObject({ package: "NRTL", henry_components: ["hydrogen"] });
  const manual = flowsheetReducer(current, { type: "set_package", package: "NRTL", henry: ["hydrogen"] });
  expect(manual.thermo).toEqual(current.thermo);
  expect(hasAutomaticMethod(manual)).toBe(false);
});

it("updates the method on feed table import and undoes the import together with it", () => {
  let doc: Flowsheet = { ...newFlowsheet("Import"), units: [{ id: "FEED-1", type: "feed" }, { id: "P-1", type: "pump" }],
    streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "P-1", port: "in" } }] };
  doc = add(add(doc, water), hydrogen);
  const next = historyReducer(startHistory(doc), { type: "edit", group: 1, action: {
    type: "set_feeds", states: { S1: { pressure: pressure(1500000) } },
  } });
  expect(next.doc.thermo.package).toBe("PR");
  expect(historyReducer(next, { type: "undo" }).doc).toBe(doc);
});

it("preserves the saved method on open and restores automatic mode from files and drafts", () => {
  const saved = add(add(emptyFlowsheet("Old or imported case"), ethanol), water);
  const opened = parseDocument(JSON.stringify(saved));
  expect(opened).toEqual({ ok: true, doc: saved });
  expect(hasAutomaticMethod(saved)).toBe(false);
  expect(add(saved, hydrogen).thermo.package).toBe("PR");
  const automaticDoc = flowsheetReducer(saved, automatic);
  expect(automaticDoc.thermo.package).toBe("NRTL");
  expect(parseDocument(JSON.stringify(automaticDoc))).toEqual({ ok: true, doc: automaticDoc });
  saveDraft(automaticDoc);
  const draft = loadDraft()!;
  expect(draft).toEqual(automaticDoc);
  expect(hasAutomaticMethod(draft)).toBe(true);
  const replacedDrawing = flowsheetReducer(draft, { type: "set_drawing", drawing: { notes: [] } });
  expect(hasAutomaticMethod(replacedDrawing)).toBe(true);
  localStorage.removeItem("opd.draft");
});

it("keeps the process mode when an equipment method is chosen", () => {
  const doc = { ...newFlowsheet("Unit"), units: [{ id: "F", type: "flash", thermo: { package: "PR" as const } }] };
  const next = flowsheetReducer(doc, { type: "in_unit", id: "F", action: { type: "set_package", package: "SRK" } });
  expect(next.units[0].thermo?.package).toBe("SRK");
  expect(hasAutomaticMethod(next)).toBe(true);
});

it("leaves the saved assignment method locked even when a pressure input is edited", () => {
  const doc = {
    ...newFlowsheet("Assignment"),
    components: [{ id: "water", ...water }],
    units: [{ id: "F", type: "flash" }],
    assignment: { title: "Assignment", inputs: [], targets: [] },
  };
  expect(hasAutomaticMethod(doc)).toBe(false);
  const next = flowsheetReducer(doc, { type: "set_spec", id: "F", name: "pressure", quantity: pressure(101325) });
  expect(next.thermo.package).toBe("PR");
  expect(flowsheetReducer(next, automatic)).toBe(next);
});
