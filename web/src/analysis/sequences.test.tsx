import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { beforeEach, expect, it, vi } from "vitest";
import { EngineProvider } from "@/engine/EngineProvider";
import type { EngineClient } from "@/engine/client";
import i18n from "@/i18n";
import type { Flowsheet } from "@/opd/types";
import { BOOK_KEY, Documents } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import * as persistence from "@/state/persistence";
import type { SequenceReport } from "@/report/sequences";
import { flowsheetOf, type Comparison } from "@/synthesis/comparison";
import { clearSessions } from "@/synthesis/session";
import { fakeEngine } from "@/test/render";
import { UnitSetProvider } from "@/units/UnitSetProvider";
import costlier from "../synthesis/fixtures/costlier.json";
import equal from "../synthesis/fixtures/indistinguishable.json";
import failed from "../synthesis/fixtures/not_converged.json";
import four from "../synthesis/fixtures/four_components.json";
import generated from "../synthesis/fixtures/generated.json";
import halted from "../synthesis/fixtures/halted.json";
import infeasible from "../synthesis/fixtures/infeasible.json";
import eliminated from "../synthesis/fixtures/eliminated.json";
import { sixComponents } from "../synthesis/fixtures/six_components";
import { SequenceComparison } from "./SequenceComparison";
import { SequenceTool } from "./SequenceTool";

/** The tests may treat invented data as calculated; the app refuses them (see the test of that). */
interface Answer { comparison: Comparison; report: SequenceReport }
function calculated(data: unknown): Answer {
  const { comparison, report } = structuredClone(data as Answer);
  return { comparison: { ...comparison, origin: "calculated" }, report: { ...report, origin: "calculated", notes: report.notes.filter((n) => n.code !== "fixture") } };
}
const ALKANES: Flowsheet = {
  format: "opd-flowsheet", version: "0.1", name: "Alkanes", thermo: { package: "PR" },
  // Not in the order of their boiling points.
  components: [{ id: "heptane", name: "n-Heptane", cas: "142-82-5" }, { id: "pentane", name: "n-Pentane", cas: "109-66-0" }, { id: "hexane", name: "n-Hexane", cas: "110-54-3" }],
  units: [{ id: "FEED-1", type: "feed" }],
  streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "P-1", port: "in" }, state: {
    temperature: { value: 330, unit: "K" }, pressure: { value: 2e5, unit: "Pa" }, molar_flow: { value: 100, unit: "mol/s" },
    mole_fractions: { pentane: 0.2, hexane: 0.3, heptane: 0.5 } } }],
};

function Page() {
  const [there, setThere] = useState(true);
  return <><output>{useFlowsheet().doc.name}</output><button onClick={() => setThere(!there)}>Other page</button>{there && <SequenceTool />}</>;
}
function mount(calculate: EngineClient["calculate"], doc = ALKANES) {
  localStorage.setItem(BOOK_KEY, JSON.stringify({ docs: [doc], index: 0 }));
  return render(<EngineProvider create={() => ({ ...fakeEngine(), calculate })}><Documents><Page /></Documents></EngineProvider>);
}
const answering = (data: unknown) => vi.fn(async (..._: unknown[]) => ({ ok: true, ...(data as Answer), issues: [] }) as never);
async function compare(name = "Compare") {
  const button = screen.getByRole("button", { name });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
}
const show = (data: unknown) => render(<EngineProvider create={() => fakeEngine()}><UnitSetProvider initial="METRIC"><SequenceComparison {...(data as Answer)} /></UnitSetProvider></EngineProvider>);

beforeEach(async () => { await i18n.changeLanguage("en"); localStorage.clear(); clearSessions(); });

it("asks for the sequences in SI, from light to heavy, with the feed of the flowsheet", async () => {
  const call = answering(calculated(costlier));
  mount(call);
  await compare();
  expect(await screen.findByRole("heading", { name: "2 sequences" })).toBeInTheDocument();
  expect(call.mock.calls.map(([name]) => name)).toEqual(["distillation_sequences", "screen_sequences", "evaluate_sequences", "evaluate_sequences", "cost_sequences"].flatMap((step) => [step, "sequence_report"]));
  expect(call.mock.calls[8][2]).toEqual({ operating_hours: 8000, capital_charge: 0.2, relative_uncertainty: 0.1, budget: 0 });
  expect(call.mock.calls[0][2]).toEqual({
    components: ["pentane", "hexane", "heptane"], reflux_ratio_factor: 1.2,
    feed: { temperature: { value: 330, unit: "K" }, pressure: { value: 2e5, unit: "Pa" }, molar_flow: { value: 100, unit: "mol/s" },
      mole_fractions: { pentane: 0.2, hexane: 0.3, heptane: 0.5 } },
    targets: ["pentane", "hexane", "heptane"].map((component) => ({ component, purity: 0.98, recovery: 0.98 })),
  });
});

it("says what is missing before it calculates", async () => {
  mount(answering(calculated(costlier)));
  fireEvent.change(screen.getByLabelText("n-Pentane Feed"), { target: { value: "0,4" } });
  fireEvent.blur(screen.getByLabelText("n-Pentane Feed"));
  expect(screen.getByText("The composition must add up to 1.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Compare" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Normalize" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Compare" })).toBeEnabled());
  fireEvent.click(screen.getByRole("checkbox", { name: "n-Hexane" }));
  expect(screen.getByText("Choose 3 to 6 components.")).toBeInTheDocument();
});

it("never shows test data as a result", async () => {
  mount(answering(costlier));
  await compare();
  expect(await screen.findByRole("alert")).toHaveTextContent("test data, not a calculation");
  expect(screen.queryByRole("article")).not.toBeInTheDocument();
  show(costlier);
  expect(screen.queryByRole("article")).not.toBeInTheDocument();
});

it("opens any alternative as a process of its own and leaves the old one as it was", async () => {
  mount(answering(calculated(generated)));
  await compare();
  const cards = await screen.findAllByRole("article");
  expect(cards.map((c) => c.getAttribute("aria-label")).sort()).toEqual(["A/BC, B/C", "AB/C, A/B"]);
  fireEvent.click(within(screen.getByRole("article", { name: "AB/C, A/B" })).getByRole("button", { name: "Open as flowsheet" }));
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Sequence AB/C, A/B"));
  await waitFor(() => {
    const { docs } = JSON.parse(localStorage.getItem(BOOK_KEY)!);
    expect(docs[0]).toEqual(ALKANES);
    expect(docs[1].units).toEqual(generated.comparison.candidates[1].document.units);
    expect(persistence.parseDocument(JSON.stringify(docs[1])).ok).toBe(true);
  });
});

it("goes on while another page is open and shows the answer afterwards", async () => {
  let answer!: (data: unknown) => void;
  const first = new Promise<never>((resolve) => { answer = resolve as typeof answer; });
  const call = vi.fn(() => first); // the report comes with the same answer
  mount(call);
  await compare();
  expect(await screen.findByRole("button", { name: "Stop" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Other page" }));
  expect(screen.queryByRole("button", { name: "Stop" })).not.toBeInTheDocument();
  answer({ ok: true, ...calculated(costlier), issues: [] });
  fireEvent.click(screen.getByRole("button", { name: "Other page" }));
  expect(await screen.findByRole("heading", { name: "2 sequences" })).toBeInTheDocument();
  expect(call).toHaveBeenCalledTimes(10);
});

it("offers a search once there are costs, and shows how far it is", async () => {
  URL.createObjectURL = vi.fn(() => "blob:signal");
  URL.revokeObjectURL = vi.fn();
  const waiting = new Promise<never>(() => {});
  const call = vi.fn(async (name: string, _doc: unknown, request: { budget?: number }, onPartial?: (p: { step: number }) => void) => {
    if (name === "cost_sequences" && request.budget) { onPartial!({ step: 1 }); return waiting; }
    return { ok: true, ...calculated(costlier), issues: [] };
  });
  mount(call as never);
  expect(screen.queryByRole("button", { name: "Search" })).not.toBeInTheDocument();
  await compare();
  const card = await screen.findByRole("region", { name: "Improve the designs" });
  await waitFor(() => expect(within(card).getByRole("button", { name: "Search" })).toBeEnabled());
  fireEvent.click(within(card).getByRole("button", { name: "Search" }));
  expect(await within(card).findByText("Run 2 of 8")).toBeInTheDocument();
  fireEvent.click(within(card).getByRole("button", { name: "Stop" }));
  expect(within(card).getByRole("button", { name: "Stopping…" })).toBeDisabled();
  expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:signal");
});

it("puts the accepted sequence first, with its cost, uncertainty, products and reasons", () => {
  show(calculated(costlier));
  const [best, other] = screen.getAllByRole("article");
  expect(best).toHaveAccessibleName("A/BC, B/C");
  expect(best).toHaveTextContent("Accepted");
  expect(best).toHaveTextContent("500,000 ± 30,000 USD/year");
  expect(best).toHaveTextContent("1,200.00 kW"); // in the units of the user
  expect(best).toHaveTextContent("Calculation tests.sequence_cases:figure"); // and with its source
  expect(within(best).getAllByRole("row")).toHaveLength(4);
  expect(other).toHaveTextContent("Rejected");
  expect(within(other).getByRole("list", { name: "Why" })).toHaveTextContent(/A\/BC, B\/C costs 500,000 USD\/year/); // the name of the sequence, not its id
  expect(screen.getByRole("region", { name: "Economic basis" })).toHaveTextContent("Cost year: 2020");
  expect(screen.getByRole("region", { name: "Result" })).toHaveTextContent("Lowest annual cost of the sequences that could be compared: A/BC, B/C.");
});

it("says when two sequences cannot be distinguished", () => {
  show(calculated(equal));
  const cards = screen.getAllByRole("article");
  for (const card of cards) expect(card).toHaveTextContent("Accepted");
  expect(cards[1]).toHaveTextContent("Cannot be distinguished from AB/C, A/B");
});

it("keeps a failed solution apart from a target that cannot be met", () => {
  const page = show(calculated(failed));
  expect(screen.getByRole("article", { name: "AB/C, A/B" })).toHaveTextContent("No verdict");
  expect(screen.getByRole("article", { name: "AB/C, A/B" })).toHaveTextContent("did not converge");
  page.unmount();
  show(calculated(infeasible));
  expect(screen.getByRole("article", { name: "A/BC, B/C" })).toHaveTextContent("Rejected");
  expect(screen.getByRole("article", { name: "A/BC, B/C" })).toHaveTextContent("targets out of reach");
});

it("says why the screening left a sequence out", () => {
  show(calculated(eliminated));
  const card = screen.getByRole("article", { name: "AB/C, A/B" });
  expect(card).toHaveTextContent("left out");
  expect(card).toHaveTextContent("by more than the error of the method");
});

it("marks four components as not validated", () => {
  show(calculated(four));
  expect(screen.getByRole("region", { name: "Result" })).toHaveTextContent("are not validated, and no sequence is accepted.");
  expect(screen.getAllByRole("article")).toHaveLength(5);
});

it("says why it stopped at an azeotrope, and still opens the flowsheets", () => {
  show(calculated(halted));
  expect(screen.getByRole("region", { name: "Result" })).toHaveTextContent("form an azeotrope at 57.35 °C");
  expect(screen.getAllByRole("article")).toHaveLength(2);
});

it("filters all 42 distinct six-component trees and loads details on demand", async () => {
  show(calculated(sixComponents));
  const cards = screen.getAllByRole("article");
  expect(cards.map((card) => card.getAttribute("aria-label"))).toEqual(sixComponents.report.candidates.map((c) => c.structure));
  expect(new Set(sixComponents.report.candidates.map((c) => c.structure)).size).toBe(42);
  expect(screen.getAllByText("Not validated", { exact: true })).toHaveLength(42);
  expect(screen.queryByRole("img", { name: /Drawing of sequence/ })).not.toBeInTheDocument();
  fireEvent.click(within(cards[0]).getByText("Sequence details"));
  expect(await within(cards[0]).findByRole("img", { name: /Drawing of sequence/ })).toBeInTheDocument();
  expect(screen.getAllByRole("img", { name: /Drawing of sequence/ })).toHaveLength(1);

  const verdict = screen.getByRole("combobox", { name: "Verdict" });
  expect(within(verdict).getByRole("option", { name: "Rejected (1)" })).toBeInTheDocument();
  fireEvent.change(verdict, { target: { value: "rejected" } });
  expect(screen.getByText("Showing 1 of 42 sequences")).toBeInTheDocument();
  expect(screen.getByRole("article")).toHaveAccessibleName(sixComponents.report.candidates[41].structure);
  fireEvent.change(verdict, { target: { value: "" } });

  fireEvent.change(screen.getByRole("combobox", { name: "First split" }), { target: { value: "ABCDE/F" } });
  expect(screen.getAllByRole("article")).toHaveLength(14);
  fireEvent.change(screen.getByRole("searchbox", { name: "Search reasons" }), { target: { value: "solved rigorously" } });
  expect(screen.getByText("Showing 13 of 42 sequences")).toBeInTheDocument();
  fireEvent.change(screen.getByRole("combobox", { name: "Result filter" }), { target: { value: "validated" } });
  expect(screen.getByText("Showing 0 of 42 sequences")).toBeInTheDocument();
  expect(screen.queryByRole("article")).not.toBeInTheDocument();
});

it("uses rigorous solve status independently of published validation", () => {
  show(calculated(costlier));
  const evidence = screen.getByRole("combobox", { name: "Result filter" });
  expect(within(evidence).getByRole("option", { name: "Rigorously solved only (2)" })).toBeInTheDocument();
  fireEvent.change(evidence, { target: { value: "solved" } });
  expect(screen.getAllByRole("article")).toHaveLength(2);
  expect(screen.getAllByText("Not validated", { exact: true })).toHaveLength(2);
});

it("compares up to three selected trees in report order, even when filtered out", () => {
  show(calculated(sixComponents));
  const choices = screen.getAllByRole("checkbox");
  for (const index of [41, 2, 0]) fireEvent.click(choices[index]);
  expect(choices[1]).toBeDisabled();
  expect(screen.getByText("3 of 3 selected")).toBeInTheDocument();
  fireEvent.change(screen.getByRole("combobox", { name: "Verdict" }), { target: { value: "rejected" } });
  const compareSelected = screen.getByRole("button", { name: "Compare selected" });
  fireEvent.click(compareSelected);
  const panel = screen.getByRole("region", { name: "Compare selected" });
  expect(within(panel).getAllByRole("article").map((c) => c.getAttribute("aria-label"))).toEqual(
    [0, 2, 41].map((k) => sixComponents.report.candidates[k].structure),
  );
  fireEvent.click(screen.getByRole("button", { name: "Clear selection" }));
  expect(compareSelected).toBeDisabled();
  expect(panel).not.toBeInTheDocument();
});

it("saves and opens the rejected six-component tree from its compact row", async () => {
  const rejected = sixComponents.comparison.candidates[41];
  mount(answering(calculated(sixComponents)), sixComponents.comparison.candidates[0].document);
  await compare();
  const card = await screen.findByRole("article", { name: rejected.structure });
  const expected = { ...rejected.document, name: `Sequence ${rejected.structure}` };
  const download = vi.spyOn(persistence, "downloadDocument").mockImplementation(() => {});
  try {
    fireEvent.click(within(card).getByRole("button", { name: "Save as file" }));
    expect(download).toHaveBeenCalledWith(expected);
  } finally {
    download.mockRestore();
  }
  fireEvent.click(within(card).getByRole("button", { name: "Open as flowsheet" }));
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(expected.name));
  await waitFor(() => {
    const { docs } = JSON.parse(localStorage.getItem(BOOK_KEY)!);
    expect(docs[1]).toEqual(expected);
    expect(persistence.parseDocument(JSON.stringify(docs[1])).ok).toBe(true);
  });
});

it("opens the rigorous flowsheet once there is one, without its old results", () => {
  const candidate = calculated(costlier).comparison.candidates[0];
  candidate.rigorous.document = { ...candidate.document, name: "Rigorous", results: { converged: true } };
  expect(flowsheetOf(candidate)).toEqual({ ...candidate.document, name: "Rigorous" });
  expect(flowsheetOf(candidate, true).name).toBe(candidate.document.name);
});

it("speaks Turkish, with a decimal comma", async () => {
  await i18n.changeLanguage("tr");
  mount(answering(calculated(costlier)));
  await compare("Karşılaştır");
  const best = (await screen.findAllByRole("article"))[0];
  expect(best).toHaveTextContent("Kabul edildi");
  expect(best).toHaveTextContent("500.000 ± 30.000 USD/yıl");
  expect(best).toHaveTextContent("0,9810");
  expect(best).toHaveTextContent("Akış şeması olarak aç");
  expect(document.body.textContent).not.toMatch(/\b(analysis|sequence_report)\.\w+/);
});

it("passes on a second feed, mixed products and heat from column to column, and says that they are not validated (T1514, T1515)", async () => {
  const call = answering(calculated(costlier));
  const [stream] = ALKANES.streams;
  mount(call, { ...ALKANES, streams: [stream, { ...stream, id: "S2", state: { ...stream.state, molar_flow: { value: 50, unit: "mol/s" }, mole_fractions: { pentane: 0.5, hexane: 0.5 } } }] });
  fireEvent.change(screen.getByRole("combobox", { name: "Heat from column to column" }), { target: { value: "second" } });
  expect(screen.getByRole("note")).toHaveTextContent("Not validated");
  await compare();
  await screen.findByRole("heading", { name: "2 sequences" });
  expect(call.mock.calls[0][2]).toMatchObject({ heat_integration: { donor: "second" }, feed: { molar_flow: { value: 100 } } });

  call.mockClear();
  fireEvent.change(screen.getByRole("combobox", { name: "Second feed" }), { target: { value: "S2" } });
  fireEvent.click(screen.getByRole("checkbox", { name: "n-Hexane and n-Heptane in one product" }));
  // The engine couples only three single products from one feed.
  expect(screen.queryByRole("combobox", { name: "Heat from column to column" })).toBeNull();
  await compare();
  await waitFor(() => expect(call).toHaveBeenCalled());
  const asked = call.mock.calls[0][2] as Record<string, unknown>;
  expect(asked).toMatchObject({ feeds: [{ molar_flow: { value: 100 } }, { molar_flow: { value: 50 }, mole_fractions: { pentane: 0.5, hexane: 0.5, heptane: 0 } }],
    product_groups: [{ components: ["pentane"], purity: 0.98, recovery: 0.98 }, { components: ["hexane", "heptane"], purity: 0.98, recovery: 0.98 }] });
  for (const key of ["feed", "targets", "heat_integration"]) expect(asked).not.toHaveProperty(key);
  fireEvent.click(screen.getByRole("checkbox", { name: "n-Pentane and n-Hexane in one product" }));
  expect(screen.getByText("Keep at least two products.")).toBeVisible();
});

it("shows what one column gives the other, and a mixed product by all its names (T1514, T1515)", () => {
  const data = calculated(costlier);
  const figure = (quantity: string, value: number, unit: string) => ({ quantity, value, unit, source: 1 });
  data.report.candidates.forEach((c) => { c.heat_integration = { status: "coupled", donor: "T-2", receiver: "T-1", issues: [], figures: [figure("recovered_duty", 2347796, "W"), figure("approach_a", 11, "K")] }; });
  const [a, b, c] = data.report.components.map((x) => x.id);
  data.report.product_groups = [[a], [b, c]];
  show(data);
  expect(screen.getAllByText("T-2 heats T-1")[0]).toBeInTheDocument();
  expect(screen.getAllByText("Heat passed on")[0].nextSibling).toHaveTextContent(/2[,.]?34/);
  expect(screen.getAllByRole("cell", { name: `${data.report.components[1].name} + ${data.report.components[2].name}` })[0]).toBeInTheDocument();
});
