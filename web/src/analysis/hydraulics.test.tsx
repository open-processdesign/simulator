import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const column = EXAMPLES.find((e) => e.file === "benzene-toluene-rigorous-column.opd.json")!.doc;
const col = (unit: string, values: number[]) => ({ unit, values });

it("takes the packed height from mass transfer (T159J)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], values: { diameter: { value: 2, unit: "m" }, height: { value: 4.4, unit: "m" }, mean_hetp: { value: 0.23, unit: "m" }, pressure_drop: { value: 1600, unit: "Pa" } },
    columns: { stage: col("1", [2, 3]), flooding: col("1", [0.5, 0.7]), pressure_gradient: col("Pa/m", [300, 400]), hetp: col("m", [0.2, 0.26]),
      gas_height: col("m", [0.15, 0.16]), liquid_height: col("m", [0.05, 0.06]), wetted_share: col("1", [0.8, 0.9]) } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...column, results: { converged: true, streams: {}, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(column), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Column hydraulics" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  fireEvent.change(screen.getByLabelText("Internals"), { target: { value: "packing" } });
  fireEvent.change(screen.getByLabelText("Height per stage"), { target: { value: "rates" } });
  expect(screen.queryByRole("textbox", { name: /HETP/ })).toBeNull();
  fireEvent.change(screen.getByLabelText("Heavy component"), { target: { value: "toluene" } });
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("img", { name: "Heights along the column" })).toBeInTheDocument();
  const sent = calculate.mock.calls[0][2] as Record<string, unknown>;
  expect(sent).toMatchObject({ internals: "packing", height_from: "rates", packing_size: 0.025, critical_tension: 0.061, heavy: "toluene" });
  expect(sent).not.toHaveProperty("light");
});

it("shows the tray layout and sends the calming zone (T211)", async () => {
  const v = (value: number, unit: string) => ({ value, unit });
  const result: AnalysisResult = { ok: true, issues: [], values: { diameter: v(2, "m"), actual_trays: v(20, "1"), height: v(12, "m"), pressure_drop: v(15000, "Pa"),
    column_area: v(3.1416, "m2"), active_area: v(2.3876, "m2"), downcomer_area: v(0.377, "m2"), perforated_area: v(2.24, "m2"), hole_area: v(0.2388, "m2"),
    weir_length: v(1.523, "m"), weir_ratio: v(0.7615, "1"), downcomer_width: v(0.352, "m"), flow_path_length: v(1.296, "m"),
    hole_count: v(12162, "1"), hole_pitch: v(0.0154, "m"), downcomer_residence: v(7.5, "s") },
    columns: { stage: col("1", [2, 3]), flooding: col("1", [0.5, 0.7]), weeping: col("1", [0.4, 0.5]), downcomer_backup: col("1", [0.3, 0.4]), pressure_drop: col("Pa", [700, 750]) } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...column, results: { converged: true, streams: {}, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(column), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Column hydraulics" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByText("Tray layout")).toBeInTheDocument();
  expect(screen.getByText("Number of holes")).toBeInTheDocument();
  expect(screen.getByText("Downcomer residence time")).toBeInTheDocument();
  expect(calculate.mock.calls[0][2]).toMatchObject({ internals: "trays", calming_zone: 0.05 });
});
