import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import type { Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const example = (file: string) => EXAMPLES.find((e) => e.file === file)!.doc;
const col = (unit: string, values: number[]) => ({ unit, values });
const quantity = (value: number, unit = "1") => ({ value, unit });

function open(doc: Flowsheet, result: AnalysisResult) {
  const calculate = vi.fn(async () => result);
  renderWithApp(<AnalysisPage />, doc, (): EngineClient => ({ ...fakeEngine(), calculate }));
  return calculate;
}

const press = async () => {
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
};

describe("analysis page (T143B, T152B, T156B, T157B)", () => {
  it("asks the engine for a phase diagram and marks the azeotrope", async () => {
    const calculate = open(example("flash-drum.opd.json"), {
      ok: true, issues: [], azeotropes: [{ x: quantity(0.4), temperature: quantity(350, "K") }],
      columns: { x: col("1", [0, 0.5, 1]), bubble: col("K", [380, 360, 353]), y: col("1", [0, 0.7, 1]), dew: col("K", [380, 360, 353]) } });
    await press();
    expect(await screen.findByRole("img", { name: "T–x–y diagram" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "x–y diagram" })).toBeInTheDocument();
    expect(screen.getByText(/Azeotrope 0.4/)).toHaveTextContent("350");
    expect(calculate).toHaveBeenCalledWith("diagram", expect.anything(), { type: "txy", i: "benzene", j: "toluene", pressure: 101325 });
  });

  it("explains what is missing instead of calling the engine", () => {
    const calculate = open(example("flash-drum.opd.json"), { ok: true, issues: [] });
    fireEvent.click(screen.getByRole("button", { name: "Residue curves" }));
    expect(screen.getByText("Add at least 3 components first.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Calculate" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Column hydraulics" }));
    expect(screen.getByText("This flowsheet has no rigorous distillation column.")).toBeInTheDocument();
    expect(calculate).not.toHaveBeenCalled();
  });

  it("shows engine messages when a calculation fails", async () => {
    open(example("flash-drum.opd.json"), { ok: false, issues: [{ severity: "error", code: "diagram_no_equilibrium", message_key: "issues.diagram_no_equilibrium", target: null, params: {} }] });
    await press();
    expect(await screen.findByLabelText("Error")).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: "T–x–y diagram" })).toBeNull();
  });

  it("sends evaporator inputs in SI and lists the effects", async () => {
    const effect = (n: number) => ({ effect: n, temperature: quantity(370, "K"), pressure: quantity(9e4, "Pa"), evaporation: quantity(1.5, "kg/s"),
      liquid: quantity(4, "kg/s"), fraction: quantity(0.2), driving_force: quantity(12, "K"), duty: quantity(3e6, "W") });
    const calculate = open(example("flash-drum.opd.json"), { ok: true, issues: [], effects: [effect(1), effect(2)],
      values: { area: quantity(105, "m2"), steam: quantity(2.5, "kg/s"), steam_economy: quantity(2.03), evaporation: quantity(5, "kg/s") } });
    fireEvent.click(screen.getByRole("button", { name: "Evaporator" }));
    fireEvent.change(screen.getByLabelText("Number of effects"), { target: { value: "2" } });
    expect(screen.getByLabelText("U of effect 2").parentElement).toHaveTextContent("W/(m²·K)");
    await press();
    expect(await screen.findByText("2.03")).toBeInTheDocument();
    expect(within(screen.getByRole("table")).getAllByRole("row")).toHaveLength(3);
    expect(calculate).toHaveBeenCalledWith("evaporator", expect.anything(), expect.objectContaining({
      heat_transfer_coefficients: [3123, 1987], steam_pressure: 205500, feed: { mass_flow: 6.3, temperature: 299.85, solute_fraction: 0.1 } }));
  });
});
