import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const column = EXAMPLES.find((e) => e.file === "benzene-toluene-rigorous-column.opd.json")!.doc;
const col = (unit: string, values: number[]) => ({ unit, values });
const q = (value: number, unit: string) => ({ value, unit });

it("compares a packed column with the ideal stages (T159J2)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], species: ["benzene", "toluene"],
    values: { diameter: q(2.2, "m"), height_above: q(3, "m"), height_below: q(2.1, "m"), condenser_duty: q(-4.1e6, "W"), reboiler_duty: q(4.2e6, "W") },
    compositions: { distillate: { rate_based: [0.99, 0.01], ideal_stages: [0.9743, 0.0257] }, bottoms: { rate_based: [0.005, 0.995], ideal_stages: [0.0171, 0.9829] } },
    columns: { depth: col("m", [0, 5.1]), temperature: col("K", [354, 383]), liquid_flow: col("mol/s", [90, 190]), vapor_flow: col("mol/s", [140, 140]),
      wetted_share: col("1", [0.6, 0.7]), x_benzene: col("1", [0.99, 0.01]), x_toluene: col("1", [0.01, 0.99]) } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...column, results: { converged: true, streams: {}, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(column), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Rate-based column" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const height = screen.getByRole("textbox", { name: /Packed height above/ });
  fireEvent.change(height, { target: { value: "3" } });
  fireEvent.blur(height);
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("img", { name: "Liquid composition along the packing" })).toBeInTheDocument();
  expect(within(screen.getByRole("row", { name: /^benzene/i })).getAllByRole("cell").map((c) => c.textContent)).toEqual(["0.9900", "0.9743", "0.0050", "0.0171"]);
  expect(calculate.mock.calls[0][0]).toBe("rate_column");
  const sent = calculate.mock.calls[0][2] as Record<string, unknown>;
  expect(sent).toMatchObject({ unit: "T-1", height_above: 3, packing_size: 0.025, critical_tension: 0.061 });
  expect(sent).not.toHaveProperty("height_below");
  expect(sent).not.toHaveProperty("hetp");
});
