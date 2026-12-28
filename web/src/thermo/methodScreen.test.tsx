import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import answers from "./fixtures/butanol-water.json";
import { clearMethodSearches, WITNESSES } from "./methodSearch";
import { MethodScreen } from "./MethodScreen";

// Answers of the engine for 1-butanol and water with five methods.
const flowsheet: Flowsheet = {
  ...emptyFlowsheet("t"), thermo: { package: "PR" },
  components: [{ id: "butanol", name: "1-butanol", cas: "71-36-3" }, { id: "water", name: "water", cas: "7732-18-5" }],
};

const evidence = [{ case: "x", title: { en: "Butanol and water at 1 atm", tr: "1 atm'de bütanol ve su" }, source: { text: "A paper", url: "https://doi.org/10.1/x" },
  components: ["butanol", "water"], whole: true, methods: ["NRTL"], temperature: [365, 390], pressure: [101325, 101325], points: 5 }];

function setup(gate?: Promise<void>) {
  const asked: { call: string; request: { methods?: string[]; behaviour?: { method: string }[] } }[] = [];
  let doc: Flowsheet | undefined;
  const Doc = () => { const f = useFlowsheet(); doc = f.doc; return <button onClick={f.undo}>undo</button>; };
  const engine = {
    ...fakeEngine(),
    calculate: async (call: string, _: unknown, request: { methods?: string[]; behaviour?: { method: string }[] }) => {
      asked.push({ call, request });
      if (call === "method_evidence") return { ok: true, issues: [], cases: evidence } as never;
      if (call === "method_parameters") return answers.method_parameters as never;
      if (call === "eliminate_methods") return (request.behaviour!.length ? answers.last : answers.first) as never;
      if (request.methods![0] === "UNIQUAC") await gate;
      return { ok: true, issues: [], methods: answers.behaviour.methods.filter((m) => m.method === request.methods![0]) } as never;
    },
  };
  renderWithApp(<><MethodScreen /><Doc /></>, flowsheet, () => engine);
  return { asked, doc: () => doc! };
}

describe("Methods for the mixture side by side", () => {
  beforeEach(async () => { clearMethodSearches(); await i18n.changeLanguage("en"); });

  it("shows what is known, what remains and why the others are left out, and changes nothing by itself", async () => {
    const user = userEvent.setup();
    const { asked, doc } = setup();
    await waitFor(() => expect(screen.getByRole("button", { name: "Compare methods" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Compare methods" }));
    const remains = await screen.findByRole("table", { name: "Methods that remain" });
    expect(screen.getByText(/^A method in this list is not proven right\./)).toBeInTheDocument();
    expect(screen.getByText(/azeotrope; whether a second liquid forms is open; x\(1-butanol\) = 0\.236/)).toBeInTheDocument();
    expect(within(remains).getAllByRole("row").slice(1).map((r) => within(r).getByRole("rowheader").textContent)).toEqual([
      "Peng–RobinsonIn use", "NRTLUse", "WilsonUse", "Dortmund UNIFACUse"]);
    expect(within(remains).getByRole("row", { name: /Peng/ })).toHaveTextContent("No parameters for 1-butanol – water");
    expect(within(remains).getByRole("row", { name: /^NRTL/ })).toHaveTextContent("Butanol and water at 1 atm · A paper");
    expect(within(remains).getByRole("row", { name: /^Dortmund/ })).toHaveTextContent("None compared with this method");
    expect(within(remains).getByRole("row", { name: /^Wilson/ })).toHaveTextContent("May miss a second liquid of 1-butanol – water: parameters fitted to measurements point to one (NRTL, Dortmund UNIFAC), but it was not measured");
    const out = screen.getByRole("table", { name: "Left out (1)", hidden: true });
    expect(out).toHaveTextContent("Cannot give the azeotrope of 1-butanol – water");
    expect(out).toHaveTextContent("Smith, Van Ness & Abbott");
    // One question per method, and the methods that say what is known come first.
    const behaviour = asked.filter((a) => a.call === "method_behaviour").map((a) => a.request.methods![0]);
    expect(new Set(behaviour).size).toBe(behaviour.length);
    expect(behaviour[0]).toBe(WITNESSES[0]);
    expect(behaviour).not.toContain("IDEAL");
    expect(document.body.textContent).not.toContain("method_search.");
    expect(doc()).toEqual(flowsheet);

    await user.click(within(remains).getByRole("button", { name: "Use NRTL" }));
    expect(doc().thermo.package).toBe("NRTL");
    expect(screen.queryByText(/This comparison is for the earlier mixture/)).toBeNull(); // the choice does not make it old
    await user.click(screen.getByRole("button", { name: "undo" }));
    expect(doc()).toEqual(flowsheet);
  });

  it("stops after the method that runs and keeps what is known", async () => {
    const user = userEvent.setup();
    let open!: () => void;
    const { asked } = setup(new Promise<void>((next) => { open = next; }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Compare methods" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Compare methods" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("now UNIQUAC"));
    await user.click(screen.getByRole("button", { name: "Stop" }));
    open();
    expect(await screen.findByText(/^Stopped after 2 of/)).toBeInTheDocument();
    expect(asked.filter((a) => a.call === "method_behaviour").map((a) => a.request.methods![0])).toEqual(["NRTL", "UNIQUAC"]);
    expect(screen.getByRole("table", { name: "Methods that remain" })).toBeInTheDocument();
  });

  it("speaks Turkish", async () => {
    await i18n.changeLanguage("tr");
    const user = userEvent.setup();
    setup();
    await waitFor(() => expect(screen.getByRole("button", { name: "Yöntemleri karşılaştır" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Yöntemleri karşılaştır" }));
    expect(await screen.findByText(/^Kalan yöntem: 4\./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "NRTL kullan" })).toBeInTheDocument();
  });
});
