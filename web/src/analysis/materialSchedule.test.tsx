import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const flash = EXAMPLES.find((e) => e.file.startsWith("flash"))!.doc;
const drum = flash.units.find((u) => u.type === "flash")!.id;

it("sends a line only when it is complete, in SI, and shows the open points (T284)", async () => {
  const calculate = vi.fn(async (_name: string, _doc: unknown, request: { rows: object[] }) => ({
    ok: true, issues: [], solved: true, rows: request.rows.map((r) => ({ grade: "", ...r, service: { temperature_max: 400, pressure_max: 200000, components: [], phases: ["liquid"] } })),
    open_points: request.rows.length ? [{ check: "design_temperature_below_service", node: { kind: "unit", id: drum }, service: 400 }] : [{ check: "unit_without_row", node: { kind: "unit", id: drum } }],
  }));
  renderWithApp(<AnalysisPage />, flash, (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Materials schedule" }));
  expect(await screen.findByText(`${drum} has no material yet.`)).toBeInTheDocument();
  // Feeds and products have no equipment of their own.
  expect(within(screen.getByLabelText("Unit or stream")).queryByText(/Feed/)).toBeNull();
  fireEvent.change(screen.getByLabelText("Unit or stream"), { target: { value: `unit:${drum}` } });
  fireEvent.click(screen.getByRole("button", { name: "Add a line" }));
  expect(screen.getByText("incomplete, not checked")).toBeInTheDocument();
  const type = (label: string, value: string) => { const input = screen.getByLabelText(label); fireEvent.change(input, { target: { value } }); fireEvent.blur(input); };
  type("Material", "Example steel");
  type("Corrosion allowance [mm]", "3");
  type("Design temperature", "350");
  type("Design pressure, absolute", "300000");
  await waitFor(() => expect(calculate.mock.lastCall![2].rows).toHaveLength(1));
  const [row] = calculate.mock.lastCall![2].rows as { corrosion_allowance: number; design_temperature: number; node: object; part: string }[];
  expect(row).toMatchObject({ node: { kind: "unit", id: drum }, part: "shell", corrosion_allowance: 0.003, status: "proposed" });
  expect(await screen.findByText(new RegExp(`${drum}: the design temperature is below the .* in operation`))).toBeInTheDocument();
});
