import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { beforeEach, expect, it, vi } from "vitest";
import { EngineProvider } from "@/engine/EngineProvider";
import type { EngineClient } from "@/engine/client";
import i18n from "@/i18n";
import type { Flowsheet } from "@/opd/types";
import { BOOK_KEY, Documents } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { parseDocument } from "@/state/persistence";
import type { Comparison } from "@/synthesis/comparison";
import { flowsheetOf, ranked } from "@/synthesis/comparison";
import { clearSessions } from "@/synthesis/session";
import { fakeEngine } from "@/test/render";
import { UnitSetProvider } from "@/units/UnitSetProvider";
import failures from "../synthesis/fixtures/failures.json";
import halted from "../synthesis/fixtures/halted.json";
import screened from "../synthesis/fixtures/screened.json";
import ternary from "../synthesis/fixtures/ternary.json";
import { SequenceComparison } from "./SequenceComparison";
import { SequenceTool } from "./SequenceTool";

/** The tests may treat invented data as calculated; the app refuses them (see the test of that). */
const calculated = (data: unknown) => ({ ...structuredClone(data as Comparison), origin: "calculated" as const });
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
const answering = (data: unknown) => vi.fn(async (..._: unknown[]) => ({ ok: true, comparison: data, issues: [] }) as never);
async function compare(name = "Compare") {
  const button = screen.getByRole("button", { name });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
}
const show = (data: unknown) => render(<EngineProvider create={() => fakeEngine()}><UnitSetProvider initial="METRIC"><SequenceComparison comparison={data as Comparison}
  names={{ butane: "n-Butane", pentane: "n-Pentane", hexane: "n-Hexane", heptane: "n-Heptane" }} /></UnitSetProvider></EngineProvider>);

beforeEach(async () => { await i18n.changeLanguage("en"); localStorage.clear(); clearSessions(); });

it("asks for the sequences in SI, from light to heavy, with the feed of the flowsheet", async () => {
  const call = answering(calculated(ternary));
  mount(call);
  await compare();
  expect(await screen.findByRole("heading", { name: "2 sequences" })).toBeInTheDocument();
  expect(call).toHaveBeenCalledTimes(1); // the steps after it are not in the engine yet
  expect(call.mock.calls[0][0]).toBe("distillation_sequences");
  expect(call.mock.calls[0][2]).toEqual({
    components: ["pentane", "hexane", "heptane"], reflux_ratio_factor: 1.2,
    feed: { temperature: { value: 330, unit: "K" }, pressure: { value: 2e5, unit: "Pa" }, molar_flow: { value: 100, unit: "mol/s" },
      mole_fractions: { pentane: 0.2, hexane: 0.3, heptane: 0.5 } },
    targets: ["pentane", "hexane", "heptane"].map((component) => ({ component, purity: 0.98, recovery: 0.98 })),
  });
});

it("says what is missing before it calculates", async () => {
  mount(answering(calculated(ternary)));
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
  mount(answering(ternary));
  await compare();
  expect(await screen.findByRole("alert")).toHaveTextContent("test data, not a calculation");
  expect(screen.queryByRole("article")).not.toBeInTheDocument();
  show(ternary);
  expect(screen.queryByRole("article")).not.toBeInTheDocument();
});

it("opens any alternative as a process of its own and leaves the old one as it was", async () => {
  mount(answering(calculated(failures)));
  await compare();
  const cards = await screen.findAllByRole("article");
  expect(cards.map((c) => c.getAttribute("aria-label")).sort()).toEqual(["A/BC, B/C", "AB/C, A/B"]);
  fireEvent.click(within(screen.getByRole("article", { name: "AB/C, A/B" })).getByRole("button", { name: "Open as flowsheet" }));
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Sequence AB/C, A/B"));
  await waitFor(() => {
    const { docs } = JSON.parse(localStorage.getItem(BOOK_KEY)!);
    expect(docs[0]).toEqual(ALKANES);
    expect(docs[1].units).toEqual(failures.candidates[1].document.units);
    expect(parseDocument(JSON.stringify(docs[1])).ok).toBe(true);
  });
});

it("goes on while another page is open and shows the answer afterwards", async () => {
  let answer!: (data: unknown) => void;
  const call = vi.fn(() => new Promise<never>((resolve) => { answer = resolve as typeof answer; }));
  mount(call);
  await compare();
  expect(await screen.findByRole("button", { name: "Stop" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Other page" }));
  expect(screen.queryByRole("button", { name: "Stop" })).not.toBeInTheDocument();
  answer({ ok: true, comparison: calculated(ternary), issues: [] });
  fireEvent.click(screen.getByRole("button", { name: "Other page" }));
  expect(await screen.findByRole("heading", { name: "2 sequences" })).toBeInTheDocument();
  expect(call).toHaveBeenCalledTimes(1);
});

it("puts the accepted sequence first, with its cost, uncertainty and products", () => {
  show(calculated(ternary));
  const [best, other] = screen.getAllByRole("article");
  expect(best).toHaveAccessibleName("AB/C, A/B");
  expect(best).toHaveTextContent("Accepted");
  expect(best).toHaveTextContent("1,100,000 ± 100,000 USD/year");
  expect(within(best).getAllByRole("row")).toHaveLength(4);
  expect(other).toHaveTextContent("Rejected");
  expect(screen.getByRole("region", { name: "Economic basis" })).toHaveTextContent("Costs in USD of 2024");
  expect(best).toHaveTextContent("4,250 kW"); // in the units of the user, with its source
  expect(best).toHaveTextContent("Calculated: invented for a test");
});

it("keeps a failed solution apart from a target that cannot be met", () => {
  show(calculated(failures));
  const [undecided, rejected] = screen.getAllByRole("article");
  expect(undecided).toHaveTextContent("Undecided");
  expect(undecided).toHaveTextContent("did not converge");
  expect(rejected).toHaveTextContent("Rejected");
  expect(rejected).toHaveTextContent("target cannot be met");
});

it("marks four components as not validated and shows what the screening left out last", () => {
  show(calculated(screened));
  expect(screen.getByText(/four components and more are not validated/)).toBeInTheDocument();
  const cards = screen.getAllByRole("article");
  expect(cards).toHaveLength(5);
  expect(cards[4]).toHaveTextContent("left out");
  expect(cards[0]).toHaveTextContent("kept");
});

it("stops at an azeotrope but still opens the flowsheets", () => {
  show(calculated(halted));
  expect(screen.getByRole("alert")).toHaveTextContent("Stopped before the comparison");
  expect(screen.getAllByRole("article")).toHaveLength(2);
});

it("shows forty-two sequences a dozen at a time", () => {
  const data = calculated(screened), first = data.candidates[0];
  show({ ...data, candidates: Array.from({ length: 42 }, (_, k) => ({ ...first, id: `SEQ-${k + 1}` })) });
  expect(screen.getAllByRole("article")).toHaveLength(12);
  fireEvent.click(screen.getByRole("button", { name: "Show all 42" }));
  expect(screen.getAllByRole("article")).toHaveLength(42);
});

it("opens the rigorous flowsheet once there is one, without its old results", () => {
  const candidate = calculated(ternary).candidates[0];
  candidate.rigorous.document!.results = { converged: true };
  expect(flowsheetOf(candidate)).toEqual({ ...candidate.rigorous.document, results: undefined });
  expect(flowsheetOf(candidate, true).units).toEqual(candidate.document.units);
  expect(ranked([]).length).toBe(0);
});

it("speaks Turkish, with a decimal comma", async () => {
  await i18n.changeLanguage("tr");
  mount(answering(calculated(ternary)));
  await compare("Karşılaştır");
  const best = (await screen.findAllByRole("article"))[0];
  expect(best).toHaveTextContent("Kabul");
  expect(best).toHaveTextContent("1.100.000 ± 100.000");
  expect(best).toHaveTextContent("0,981");
  expect(best).toHaveTextContent("Akış şeması olarak aç");
});
