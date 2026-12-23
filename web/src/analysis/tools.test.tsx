import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import type { Flowsheet } from "@/opd/types";
import { flowsheetReducer } from "@/state/flowsheet";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { readData } from "./regressionData";

const example = (file: string) => EXAMPLES.find((e) => e.file === file)!.doc;
const col = (unit: string, values: (number | null)[]) => ({ unit, values });
const same = (_: string, v: number) => v;

function open(doc: Flowsheet, tool: string, result: AnalysisResult) {
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, doc, (): EngineClient => ({ ...fakeEngine(), calculate }) as EngineClient);
  fireEvent.click(screen.getByRole("button", { name: tool }));
  return calculate;
}

const press = async () => {
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
};

describe("measured data (T150B)", () => {
  it("reads spreadsheet rows, skips the heading and allows a missing y", () => {
    const { points } = readData("P\tx\ty\n12,3\t0,1\t0,2\n15.1 0.3\n\n", "isothermal", 323.15, (_, v) => v * 1000);
    expect(points).toEqual([
      { temperature: 323.15, pressure: 12300, x: 0.1, y: 0.2 }, { temperature: 323.15, pressure: 15100, x: 0.3 }]);
  });

  it("reads comma-separated rows with a decimal point", () => {
    expect(readData("350.1,101325,0.1,0.2", "both", 0, same).points).toEqual([{ temperature: 350.1, pressure: 101325, x: 0.1, y: 0.2 }]);
  });

  it("names the first row it cannot read", () => {
    expect(readData("350 0.1 0.2\n351 abc", "isobaric", 1e5, same)).toEqual({ points: null, row: 2 });
    expect(readData("350", "isobaric", 1e5, same)).toEqual({ points: null, row: 1 });
  });
});

describe("fitted parameters (T150B)", () => {
  it("replace the pair's entries of the same name and keep their source", () => {
    const doc = structuredClone(example("flash-drum.opd.json"));
    const entry = (i: string, j: string, value: number, source: string) => ({ i, j, name: "kij", value, source }) as never;
    doc.thermo.binary_parameters = [entry("toluene", "benzene", 0.1, "user"), entry("benzene", "x", 0.2, "user")];
    const next = flowsheetReducer(doc, { type: "set_parameters", parameters: [entry("benzene", "toluene", 0.01, "regression")] });
    expect(next.thermo.binary_parameters).toEqual([entry("benzene", "x", 0.2, "user"), entry("benzene", "toluene", 0.01, "regression")]);
  });
});

describe("analysis tools (T144B, T150B, T151B)", () => {
  it("needs a solved column for McCabe–Thiele", () => {
    open(example("benzene-toluene-rigorous-column.opd.json"), "McCabe–Thiele", { ok: true, issues: [] });
    expect(screen.getByRole("button", { name: "Calculate" })).toBeDisabled();
  });

  it("fits pasted data and stores the parameters", async () => {
    const calculate = open(example("flash-drum.opd.json"), "Fit VLE data", {
      ok: true, issues: [], pressure_deviation: 0.0123, vapor_deviation: null,
      parameters: [{ i: "benzene", j: "toluene", name: "kij", value: 0.0214, source: "regression" }] as never,
      standard_errors: [{ i: "benzene", j: "toluene", name: "kij", value: 0.001 }],
      columns: { temperature: col("K", [323.15, 323.15]), x: col("1", [0.2, 0.6]), pressure: col("Pa", [2e4, 3e4]), pressure_calculated: col("Pa", [2.1e4, 2.9e4]),
        y: col("1", [null, null]), y_calculated: col("1", [0.4, 0.8]) } });
    expect(screen.getByText("Paste the measured data.")).toBeInTheDocument();
    fireEvent.change(screen.getByRole("textbox", { name: /Paste rows/ }), { target: { value: "20000 0.2\n30000 0.6" } });
    await press();
    expect(await screen.findByText("0.0214")).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: "x–y diagram" })).toBeNull();
    expect(calculate).toHaveBeenCalledWith("regress", expect.anything(), { i: "benzene", j: "toluene",
      data: [{ temperature: 323.15, pressure: 20000, x: 0.2 }, { temperature: 323.15, pressure: 30000, x: 0.6 }] });
    fireEvent.click(screen.getByRole("button", { name: "Use in this flowsheet" }));
    expect(screen.getByText("Saved with source Regression.")).toBeInTheDocument();
  });

  it("starts the batch reactor from the flowsheet's rate laws", async () => {
    const doc = example("ethane-cracking-pfr.opd.json");
    const calculate = open(doc, "Batch reactor", { ok: true, issues: [], values: {},
      columns: Object.fromEntries(["time", "temperature", "pressure", "volume", "heat", ...doc.components.map((c) => `n_${c.id}`)].map((k) => [k, col("1", [1, 2])])) });
    await press();
    expect(await screen.findByRole("img", { name: "Amount" })).toBeInTheDocument();
    const unit = doc.units.find((u) => u.type === "pfr")!;
    expect(calculate).toHaveBeenCalledWith("batch", expect.anything(), expect.objectContaining({ type: "reactor", energy: "isothermal", reactions: unit.options!.reactions }));
  });

  it("sends the stop condition of a batch distillation", async () => {
    const calculate = open(example("flash-drum.opd.json"), "Batch distillation", { ok: false, issues: [] });
    fireEvent.change(screen.getByRole("combobox", { name: "Stop at" }), { target: { value: "still_fraction" } });
    await press();
    await waitFor(() => expect(calculate).toHaveBeenCalledWith("batch", expect.anything(),
      { type: "distillation", charge: { benzene: 50, toluene: 50 }, pressure: 101325, stop: { component: "benzene", still_fraction: 0.5 } }));
  });
});
