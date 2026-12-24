import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { parseCurve } from "./PumpTools";

const flash = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
const q = (value: number, unit: string) => ({ value, unit });
const same = (v: number) => v;

describe("pump and system curve (T200, T201)", () => {
  it("reads rows with or without efficiency and NPSH, and names a bad row", () => {
    expect(parseCurve("0 52\n36;50;45;1,5\n\n72\t45\t68\t2.2", (v) => v / 3600, same)).toEqual({ row: null, points: [
      { flow: 0, head: 52 }, { flow: 0.01, head: 50, efficiency: 0.45, npsh: 1.5 }, { flow: 0.02, head: 45, efficiency: 0.68, npsh: 2.2 }] });
    expect(parseCurve("0 52\nfast 50", same, same).row).toBe(2);
  });

  it("sends the curve and the system and shows the operating point", async () => {
    const result: AnalysisResult = {
      ok: true, issues: [], operating_points: 1,
      values: { flow: q(0.03, "m3/s"), head: q(37, "m"), efficiency: q(0.76, "1"), shaft_power: q(14300, "W"),
        npsh_available: q(12, "m"), npsh_required: q(3.2, "m"), npsh_margin: q(8.8, "m"), stream_flow: q(0.02, "m3/s") },
      columns: { flow: { unit: "m3/s", values: [0, 0.025, 0.05] }, pump_head: { unit: "m", values: [52, 41, 12] },
        system_head: { unit: "m", values: [15, 30, 60] } },
    };
    const calculate = vi.fn(async (..._: unknown[]) => result);
    const solved = { ms: 1, result: { converged: true, issues: [], document: { ...flash, results: { converged: true, streams: {}, units: {} } } } };
    renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(flash),
      (): EngineClient => ({ ...fakeEngine(), simulate: async () => solved, calculate }) as never);
    fireEvent.click(screen.getByRole("button", { name: "Pump and system curve" }));
    const run = screen.getByRole("button", { name: "Run" });
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.click(run);
    const button = screen.getByRole("button", { name: "Calculate" });
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    expect(await screen.findByText("Shaft power")).toBeInTheDocument();
    const request = calculate.mock.calls[0][2] as { curve: { flow: number; head: number }[]; static_head: number; line: unknown; suction: unknown };
    expect(request.curve).toHaveLength(6);
    expect(request.curve[1].flow).toBeCloseTo(0.01, 9);
    expect(request).toMatchObject({ type: "operating_point", static_head: 15, line: { length: 100, diameter: 0.1023 }, suction: { height: 2 } });
  });
});

it("fills in the published curve with its source (T300)", async () => {
  const record = { id: "x", source: "https://example.org/curve", curve: [{ flow: 0.01, head: 40, efficiency: 0.5, npsh: 2 }] };
  const calculate = vi.fn(async (..._: unknown[]) => ({ ok: true, issues: [], records: [record] }));
  renderWithApp(<AnalysisPage />, structuredClone(flash), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Pump and system curve" }));
  const button = screen.getByRole("button", { name: "Use the published example" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("link", { name: "Published example" })).toHaveAttribute("href", record.source);
  expect(calculate).toHaveBeenCalledWith("pump_catalog", null, {});
  expect((screen.getAllByRole("textbox").find((b) => b.tagName === "TEXTAREA") as HTMLTextAreaElement).value).toBe("0.01\t40\t50\t2");
});
