import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { parseRows } from "./NetworkTools";

const flash = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
const q = (value: number, unit: string) => ({ value, unit });

function open(tool: string, result: AnalysisResult) {
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const solved = { ms: 1, result: { converged: true, issues: [], document: { ...flash, results: { converged: true, streams: {}, units: {} } } } };
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(flash),
    (): EngineClient => ({ ...fakeEngine(), simulate: async () => solved, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: tool }));
  return calculate;
}

const solve = async () => {
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  return () => fireEvent.click(button);
};

describe("pipe network and economic diameter (T205, T207)", () => {
  it("reads rows with names, numbers and gaps", () => {
    const toSI = (kind: string, v: number) => (kind === "pressure" ? v * 1e5 : v);
    expect(parseRows("A 0 4 -\nB 5 - 0,004", ["id", "elevation", "pressure", "demand"], ["", "length", "pressure", "volumetric_flow"], toSI, 1))
      .toEqual({ row: null, rows: [{ id: "A", elevation: 0, pressure: 4e5 }, { id: "B", elevation: 5, demand: 0.004 }] });
    expect(parseRows("1 A B 10", ["id", "from", "to", "length", "diameter"], ["", "", "", "length", "diameter"], toSI, 5).row).toBe(1);
  });

  it("solves the example network and lists pipes and nodes", async () => {
    const calculate = open("Pipe network", {
      ok: true, issues: [], iterations: 7,
      pipes: [{ id: "1", from: "A", to: "B", flow: q(0.008, "m3/s"), velocity: q(1.02, "m/s"), pressure_drop: q(5000, "Pa"), reynolds: q(1e5, "1") }],
      nodes: [{ id: "B", pressure: q(3.4e5, "Pa"), head: q(39.8, "m"), inflow: q(0.004, "m3/s") }],
    });
    (await solve())();
    expect(await screen.findByText(/7 iterations/)).toBeInTheDocument();
    const request = calculate.mock.calls[0][2] as { type: string; nodes: unknown[]; pipes: { roughness: number }[] };
    expect(request.type).toBe("network");
    expect(request.nodes).toHaveLength(5);
    expect(request.pipes).toHaveLength(6);
    expect(request.pipes[0].roughness).toBeCloseTo(4.6e-5, 12);
  });

  it("waits for the costs before it compares pipe sizes", async () => {
    open("Economic pipe diameter", { ok: true, issues: [] });
    const run = screen.getByRole("button", { name: "Run" });
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.click(run);
    expect(await screen.findByText("Enter the electricity price and the pipe cost.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Calculate" })).toBeDisabled();
  });
});
