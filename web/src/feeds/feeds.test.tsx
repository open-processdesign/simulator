import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeAll, beforeEach, describe, expect, it } from "vitest";
import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import { emptyFlowsheet, type Component, type Flowsheet } from "@/opd/types";
import { resultsCsv } from "@/results/csv";
import type { RunResults } from "@/state/RunProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { renderWithApp } from "@/test/render";
import { FeedImport, loadFeedImportDialog, openFeedImport } from "./FeedImport";
import { feedState, guessDecimal, merged, numberOf, readFeedTable, type Choices } from "./feedTable";
import { readFile, readText, readWorkbook } from "./sheets";
import { toSI, unitOf } from "./units";

const components: Component[] = [{ id: "benzene", name: "Benzene", cas: "71-43-2" }, { id: "toluene", name: "Toluene", cas: "108-88-3" }];
const choices: Choices = { decimal: ".", basis: "mole", units: { temperature: "K", pressure: "Pa", flow: "mol/s", composition: "mol/s" } };
const states = (text: string, change: Partial<Choices> = {}) => {
  const table = readFeedTable(readText(text), components)!;
  return table.streams.map((_, k) => feedState(table, k, { ...choices, decimal: table.decimal, basis: table.basis, ...change }, components));
};
function DocProbe() {
  const { doc } = useFlowsheet();
  return <output data-testid="doc">{JSON.stringify(doc)}</output>;
}
const xlsx = () => new Uint8Array(readFileSync(resolve(__dirname, "testdata/feeds.xlsx")));

describe("reading a feed table (T1025)", () => {
  it("knows units by the names people write", () => {
    expect(["°C", "[degC]", "(K)", "kmol/hr", "kg/sa", "bar(g)", "MPa", "%"].map(unitOf)).toEqual(["degC", "degC", "K", "kmol/h", "kg/h", "barg", "MPa", "%"]);
    expect(toSI("degF", 212)).toBeCloseTo(373.15, 9);
    expect(toSI("barg", 0)).toBe(101325);
    expect(toSI("lbmol/h", 1)).toBeCloseTo(0.12599788, 8);
    expect(unitOf("remark")).toBeNull();
  });

  it("reads numbers with either decimal mark", () => {
    expect(guessDecimal(["0,5", "1.234,5"])).toBe(",");
    expect(guessDecimal(["350.15", "1,234"])).toBe(".");
    expect(numberOf("1.234,5", ",")).toBe(1234.5);
    expect(numberOf("1,234.5", ".")).toBe(1234.5);
    expect(numberOf("40 %", ".")).toBe(0.4);
    expect(numberOf("n/a", ".")).toBeNaN();
    expect(numberOf("", ".")).toBeNull();
  });

  it("takes one feed per row, in English", () => {
    const [a, b] = states("Stream,Temperature [°C],Pressure (bar),Molar flow [kmol/h],Benzene,Toluene\nF1,76.85,1.01325,360,0.5,0.5\nF2,25,2,36,20,80");
    expect(a.name).toBe("F1");
    expect(a.state.temperature!.value).toBeCloseTo(350, 9);
    expect(a.state.pressure!.value).toBeCloseTo(101325, 6);
    expect(a.state.molar_flow!.value).toBeCloseTo(100, 9);
    expect(a.state.mole_fractions).toEqual({ benzene: 0.5, toluene: 0.5 });
    expect(b.state.mole_fractions).toEqual({ benzene: 0.2, toluene: 0.8 }); // per cent
    expect([...a.notes, ...b.notes]).toEqual([]);
  });

  it("takes one feed per column, in Turkish with a decimal comma", () => {
    const [a] = states("Akım;Birim;B-1\nSıcaklık;°C;26,85\nBasınç;kPa;101,325\nMolar debi;mol/s;12,5\nBenzene;–;0,25\nToluene;–;0,75");
    expect(a.state.temperature!.value).toBeCloseTo(300, 9);
    expect(a.state.pressure!.value).toBeCloseTo(101325, 6);
    expect(a.state.molar_flow!.value).toBe(12.5);
    expect(a.state.mole_fractions).toEqual({ benzene: 0.25, toluene: 0.75 });
  });

  it("adds component flows up, by moles and by mass", () => {
    const [mole] = states("T [K]\tbenzene [kmol/h]\ttoluene [kmol/h]\n350\t90\t270");
    expect(mole.state.molar_flow!.value).toBeCloseTo(100, 9);
    expect(mole.state.mole_fractions).toEqual({ benzene: 0.25, toluene: 0.75 });
    // 78.11 kg/h benzene and 92.14 kg/h toluene are one kmol/h of each (molar masses to 0.01 g/mol).
    const [mass] = states("T [K]\tbenzene [kg/h]\ttoluene [kg/h]\n350\t78.11\t92.14");
    expect(mass.state.molar_flow!.value).toBeCloseTo(2 / 3.6, 3);
    expect(mass.state.mole_fractions!.benzene).toBeCloseTo(0.5, 3);
  });

  it("says what it cannot take, instead of guessing", () => {
    const key = (text: string, change?: Partial<Choices>) => states(text, change)[0].notes.map((n) => n.key);
    expect(key("T [K],benzene,toluene\n350,0.5,0.3")).toEqual(["sum_is_wrong"]);
    expect(key("T [K],benzene,toluene\n350,0.5,0.49")).toEqual(["scaled"]);
    expect(key("T [°C],P [bar]\n-300,1")).toEqual(["below_zero"]);
    expect(key("T [K],P [bar]\nhot,1")).toEqual(["not_a_number"]);
    expect(key("T [K],Mass flow [kg/h]\n350,1000")).toEqual(["mass_needs_composition"]);
    expect(key("T [K],vapor fraction\n350,0.5")).toEqual(["vapor_fraction_left_out"]);
    expect(readFeedTable(readText("a,b\n1,2"), components)).toBeNull();
    expect(readFeedTable(readText(""), components)).toBeNull();
  });

  it("replaces temperature by vapour fraction, and keeps what the table leaves out", () => {
    const old = { temperature: { value: 300, unit: "K" }, pressure: { value: 1e5, unit: "Pa" } };
    expect(merged(old, { vapor_fraction: { value: 0, unit: "1" } })).toEqual({ pressure: old.pressure, vapor_fraction: { value: 0, unit: "1" } });
  });

  it("reads an Excel workbook, with the units, a note above the table and mass per cent", async () => {
    const sheets = await readWorkbook(xlsx());
    expect(sheets.map((s) => s.name)).toEqual(["Notes", "Feeds"]);
    const table = readFeedTable(sheets[1].rows, components)!;
    expect(table).toMatchObject({ streams: ["FEED", "FEED-2"], basis: "mass", unused: ["Remark"] });
    const { state } = feedState(table, 0, { ...choices, basis: table.basis }, components);
    expect(state.temperature!.value).toBeCloseTo(353.15, 9);
    // 4000 kg/h benzene (78.11) and 6000 kg/h toluene (92.14): 51.21 + 65.12 kmol/h.
    expect(state.molar_flow!.value).toBeCloseTo((51.21 + 65.12) / 3.6, 2);
    expect(state.mole_fractions!.benzene).toBeCloseTo(51.21 / 116.33, 4);
  });

  it("does not take an old .xls file or a damaged archive for a table", async () => {
    expect(await readFile(new File([new Uint8Array([0xd0, 0xcf, 0x11, 0xe0])], "a.xls"))).toBeNull();
    expect(await readFile(new File([xlsx().slice(0, 900)], "a.xlsx"))).toBeNull();
  });

  it("reads back the results this app writes", () => {
    const doc: Flowsheet = { ...emptyFlowsheet("t"), components, streams: [{ id: "S1", from: { unit: "F", port: "out" }, to: { unit: "P", port: "in" } }] };
    const S1 = { temperature: { value: 350, unit: "K" }, pressure: { value: 2e5, unit: "Pa" }, molar_flow: { value: 10, unit: "mol/s" }, mole_fractions: { benzene: 0.3, toluene: 0.7 } };
    const csv = resultsCsv(doc, { streams: { S1 }, units: {} } as unknown as RunResults, { separator: ",", decimal: ".", label: (k) => i18n.t(k, { lng: "en" }), unit: (n) => ({ temperature: "K", pressure: "Pa", molar_flow: "mol/s" } as Record<string, string>)[n] ?? "–", toDisplay: (_, v) => v });
    const [row] = states(csv);
    expect(row.name).toBe("S1");
    expect(row.state).toEqual(S1);
  });
});

describe("the window for feed tables (T1025)", () => {
  beforeAll(async () => { await loadFeedImportDialog(); });
  const doc: Flowsheet = {
    ...emptyFlowsheet("t"), components, units: [{ id: "FEED", type: "feed" }, { id: "P", type: "product" }],
    streams: [{ id: "S1", from: { unit: "FEED", port: "out" }, to: { unit: "P", port: "in" }, state: { pressure: { value: 3e5, unit: "Pa" } } }],
  };
  const stateNow = () => (JSON.parse(screen.getByTestId("doc").textContent!) as Flowsheet).streams[0].state!;
  beforeEach(async () => { await i18n.changeLanguage("en"); });

  it("shows what will change and changes it only when applied", async () => {
    const user = userEvent.setup();
    renderWithApp(<><FeedImport /><DocProbe /></>, doc);
    act(openFeedImport);
    await user.upload(screen.getByLabelText("Choose a file…", { selector: "input" }), new File([xlsx()], "feeds.xlsx"));
    const table = await screen.findByRole("table", { name: "What will change" });
    expect(within(table).getByLabelText("Feed for FEED")).toHaveValue("S1");
    expect(within(table).getByLabelText("Feed for FEED-2")).toHaveValue("");
    expect(stateNow()).toEqual({ pressure: { value: 3e5, unit: "Pa" } });
    await user.click(screen.getByRole("button", { name: "Apply to 1 feed" }));
    await waitFor(() => expect(stateNow().pressure!.value).toBeCloseTo(1.5e5, 6));
    expect(stateNow().temperature!.value).toBeCloseTo(353.15, 9);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("takes pasted cells and asks for a unit the table does not give", async () => {
    const user = userEvent.setup();
    renderWithApp(<><FeedImport /><DocProbe /></>, doc);
    act(openFeedImport);
    fireEvent.paste(screen.getByRole("dialog"), { clipboardData: { getData: () => "Name\tTemperature\nFEED\t25\n" } });
    expect(await screen.findByText(/does not say every unit/)).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Unit of temperature"), "degC");
    await user.click(screen.getByRole("button", { name: "Apply to 1 feed" }));
    await waitFor(() => expect(stateNow().temperature!.value).toBeCloseTo(298.15, 9));
    expect(stateNow().pressure!.value).toBe(3e5);
  });
});
