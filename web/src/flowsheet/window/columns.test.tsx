import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { EngineIssue } from "@/engine/bootstrap";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { renderWithApp } from "@/test/render";
import { SettingsWindow } from "../SettingsWindow";

const doc = (type: string): Flowsheet => ({ ...emptyFlowsheet("Columns"), units: [{ id: "U", type }],
  components: [{ id: "ethanol", name: "ethanol" }, { id: "water", name: "water" }] });
const Probe = () => <pre data-testid="unit">{JSON.stringify(useFlowsheet().doc.units[0])}</pre>;
const open = (type: string, issues: EngineIssue[] | null = null) =>
  renderWithApp(<><SettingsWindow target={{ kind: "unit", id: "U" }} issues={issues} onClose={() => {}} onTab={() => {}} /><Probe /></>, doc(type));
const unit = () => JSON.parse(screen.getByTestId("unit").textContent!);
const window_ = () => within(screen.getByRole("dialog"));
const field = (name: string) => screen.getByRole("dialog").querySelector<HTMLInputElement>(`[data-field="${name}"]`);
const missing = (spec: string): EngineIssue => ({ code: "missing_spec", severity: "error", message_key: "issue.missing_spec", target: { kind: "unit", id: "U" }, params: { target: "U", spec } });

describe("windows of the columns (T1457)", () => {
  it("puts the keys of the shortcut column beside each other and leads to a missing one", () => {
    open("shortcut_column", [missing("heavy_key")]);
    expect(window_().getByRole("status")).toHaveTextContent("Heavy key is missing");
    fireEvent.click(within(window_().getByRole("status")).getByRole("button"));
    expect(window_().getByRole("combobox", { name: "Heavy key" })).toHaveFocus();
    fireEvent.change(window_().getByRole("combobox", { name: "Light key" }), { target: { value: "ethanol" } });
    expect(unit().options).toEqual({ light_key: "ethanol" });
    for (const name of ["lk_recovery", "hk_recovery", "reflux_ratio_factor", "pressure", "pressure_drop", "condenser_temperature"]) expect(field(name), name).toBeVisible();
  });

  it("gives condenser and reboiler a mode with its value and says from where the stages are counted", () => {
    open("distillation_column");
    expect(window_().getByText(/Counted from the top/)).toBeVisible();
    expect(field("reflux_ratio")).toBeVisible();
    expect(field("distillate_rate")).toBeVisible();
    fireEvent.change(window_().getByRole("combobox", { name: "Condenser specification" }), { target: { value: "purity" } });
    expect(field("reflux_ratio")).toBeNull();
    expect(field("target_reflux_max")).toBeVisible();
    expect(field("distillate_rate")).toBeVisible();
    // The engine finds one of the two: a recovery at the reboiler brings the reflux ratio back.
    fireEvent.change(window_().getByRole("combobox", { name: "Second specification" }), { target: { value: "recovery" } });
    expect(unit().options.column_target_metric).toBe("recovery");
    expect(field("reflux_ratio")).toBeVisible();
    expect(field("distillate_rate")).toBeNull();
  });

  it.each(["absorber", "stripper"])("says at which stage the streams enter the %s", (type) => {
    open(type);
    expect(window_().getByText(/liquid enters at the top stage/)).toBeVisible();
  });
});
