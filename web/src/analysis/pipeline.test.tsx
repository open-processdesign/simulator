import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const flash = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
const q = (value: number, unit: string) => ({ value, unit });

const TABLES = {
  ok: true, issues: [], schedules: ["40", "80"], methods: ["Beggs-Brill", "Friedel"],
  sizes: [{ nps: 2, inner: 0.05248, outer: 0.0603, wall: 0.00391 }, { nps: 3, inner: 0.07793, outer: 0.0889, wall: 0.00549 }],
  surfaces: [{ group: "Seamless steel tubes", surface: "New and unused", low: 2e-5, high: 1e-4, mean: null }],
  fittings: [{ method: "2K", name: "Elbow, 90°, Standard (R/D = 1), Flanged/welded" }, { method: "3K", name: "Valve, Swing check" }],
} as unknown as AnalysisResult;

const LINE: AnalysisResult = {
  ok: true, issues: [], regime: "annular",
  values: { pressure_drop: q(25000, "Pa"), friction: q(15000, "Pa"), fittings: q(4000, "Pa"), elevation: q(6000, "Pa"),
    outlet_pressure: q(275000, "Pa"), outlet_temperature: q(329, "K"), outlet_vapor_fraction: q(0.1, "1"), diameter: q(0.07793, "m"),
    velocity_in: q(2, "m/s"), velocity_max: q(9, "m/s"), erosional_velocity: q(30, "m/s"), fittings_k: q(3.1, "1") },
  fitting_losses: [{ method: "2K", name: "Elbow, 90°, Standard (R/D = 1), Flanged/welded", count: 2, K: 0.41, equivalent_length: 1.5 }],
  columns: { position: { unit: "m", values: [0, 40, 80] }, pressure: { unit: "Pa", values: [3e5, 2.9e5, 2.75e5] },
    temperature: { unit: "K", values: [330, 329.5, 329] }, vapor_fraction: { unit: "1", values: [0, 0.05, 0.1] },
    velocity: { unit: "m/s", values: [2, 5, 9] } },
};

describe("pipe line (T204, T206, T302, T303)", () => {
  it("sends the size, the surface and the fittings, and shows the regime and the losses", async () => {
    const calculate = vi.fn(async (_name: unknown, _doc: unknown, request: unknown) =>
      ((request as { type: string }).type === "tables" ? TABLES : LINE));
    const solved = { ms: 1, result: { converged: true, issues: [], document: { ...flash, results: { converged: true, streams: {}, units: {} } } } };
    renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(flash),
      (): EngineClient => ({ ...fakeEngine(), simulate: async () => solved, calculate }) as never);
    fireEvent.click(screen.getByRole("button", { name: "Pipe line" }));
    const run = screen.getByRole("button", { name: "Run" });
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.click(run);
    await screen.findByRole("option", { name: /3 in/ });
    fireEvent.change(screen.getByLabelText("Nominal size"), { target: { value: "3" } });
    fireEvent.click(screen.getByRole("button", { name: "Add a fitting" }));
    const count = screen.getByLabelText("Number");
    fireEvent.change(count, { target: { value: "2" } });
    fireEvent.blur(count);
    fireEvent.change(screen.getByLabelText("Rise (outlet above inlet)"), { target: { value: "6" } });
    fireEvent.blur(screen.getByLabelText("Rise (outlet above inlet)"));
    const button = screen.getByRole("button", { name: "Calculate" });
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    expect(await screen.findByText("Annular")).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Elbow, 90°, Standard (R/D = 1), Flanged/welded (2K)" })).toBeInTheDocument();
    const line = calculate.mock.calls.find((c) => (c[2] as { type: string }).type === "line")!;
    expect(line[2]).toEqual({
      type: "line", stream: flash.streams[0].id, length: 100, rise: 6, nps: 3, schedule: "40",
      surface: { group: "Seamless steel tubes", surface: "New and unused" },
      fittings: [{ method: "2K", name: "Elbow, 90°, Standard (R/D = 1), Flanged/welded", count: 2 }],
      entrance: true, exit: false, method: "Beggs-Brill",
    });
  });
});
