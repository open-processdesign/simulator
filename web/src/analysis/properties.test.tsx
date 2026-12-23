import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import type { Flowsheet } from "@/opd/types";
import { flowsheetReducer } from "@/state/flowsheet";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const flash = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
const id = flash.components[0].id;
const answer: AnalysisResult = { ok: true, issues: [],
  properties: [{ property: "vapor_pressure", kind: "user", source: "my book", T_min: 280, T_max: 400, value: 12000, unit: "Pa" },
    { property: "gas_viscosity", kind: "estimate", source: "Yoon–Thodos", T_min: 200, T_max: 900, value: 7e-6, unit: "Pa*s" }],
  columns: { temperature: { unit: "K", values: [300, 350, 400] }, in_use: { unit: "Pa", values: [1e4, 5e4, 2e5], label: "my book" },
    other_1: { unit: "Pa", values: [null, 5.1e4, 2.1e5], label: "VDI Heat Atlas" } } };

describe("property data (T186)", () => {
  it("enters an equation, uses it at once and shows the sources", async () => {
    const calculate = vi.fn(async (..._: unknown[]) => answer);
    renderWithApp(<AnalysisPage />, structuredClone(flash), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
    fireEvent.click(screen.getByRole("button", { name: "Property data" }));
    const type = (label: string | RegExp, value: string) => { const field = screen.getByLabelText(label); fireEvent.change(field, { target: { value } }); fireEvent.blur(field); };
    fireEvent.change(screen.getByLabelText("Equation"), { target: { value: "ANTOINE" } });
    const use = screen.getByRole("button", { name: "Use this equation" });
    expect(use).toBeDisabled();
    type(/^Coefficients/, "6,9 1211 -52.4");
    fireEvent.change(screen.getByLabelText("Unit of the result"), { target: { value: "133.322368" } });
    type(/^Valid from/, "280");
    type(/^Valid to/, "400");
    type("Source", "my book");
    await waitFor(() => expect(use).toBeEnabled());
    fireEvent.click(use);
    expect(await screen.findByText("Entered")).toBeInTheDocument();
    expect(screen.getAllByText("VDI Heat Atlas").length).toBeGreaterThan(0);
    const [name, doc, request] = calculate.mock.calls[0] as [string, Flowsheet, unknown];
    expect(name).toBe("properties");
    expect(request).toEqual({ component: id, property: "vapor_pressure", temperature: 298.15 });
    expect(doc.components[0].correlations).toMatchObject([{ property: "vapor_pressure", equation: "ANTOINE", coefficients: [6.9, 1211, -52.4], factor: 133.322368, reference: "my book" }]);
    expect(await screen.findByRole("button", { name: "Remove" })).toBeInTheDocument();
  });

  it("keeps one equation per property and leaves no trace when removed", () => {
    const entry = { property: "vapor_pressure" as const, equation: "DIPPR101", coefficients: [1, 2], T_min: 1, T_max: 2 };
    const set = (doc: Flowsheet, correlation: typeof entry | null) => flowsheetReducer(doc, { type: "set_correlation", id, property: "vapor_pressure", correlation });
    const twice = set(set(flash, entry), { ...entry, T_max: 3 });
    expect(twice.components[0].correlations).toEqual([{ ...entry, T_max: 3 }]);
    expect(set(twice, null).components[0]).toEqual(flash.components[0]);
  });
});
