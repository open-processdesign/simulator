import { useState } from "react";
import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { EngineIssue } from "@/engine/bootstrap";
import { emptyFlowsheet, type Flowsheet, type Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import type { SettingsTab } from "@/state/SelectionProvider";
import { useSelection } from "@/state/SelectionProvider";
import { renderWithApp } from "@/test/render";
import { specGroups } from "../missingInputs";
import { EquipmentWindow } from "./EquipmentWindow";
import { OneOf } from "./OneOf";

const doc: Flowsheet = { ...emptyFlowsheet("Window test"),
  units: [{ id: "FEED-1", type: "feed" }, { id: "H-1", type: "heater", label: "Preheater" }, { id: "PROD-1", type: "product" }],
  streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "H-1", port: "in" } }] };

const close = vi.fn();
function Open({ issues }: { issues: EngineIssue[] | null }) {
  const { doc } = useFlowsheet();
  const { settings } = useSelection();
  const [tab, setTab] = useState<SettingsTab>();
  const unit = doc.units.find((u) => u.id === "H-1") as Unit;
  return <>
    <EquipmentWindow unit={unit} issues={issues} tab={tab} onTab={setTab} onClose={close}
      inputs={specGroups(unit).map((g) => <OneOf key={g.key} unit={unit} group={g} results={null} />)}
      more={<label>Extra<input data-field="extra" /></label>} />
    <pre data-testid="probe">{JSON.stringify({ specs: unit.specs, streams: doc.streams, settings })}</pre>
  </>;
}
const observed = () => JSON.parse(screen.getByTestId("probe").textContent!);
const dialog = () => within(screen.getByRole("dialog", { name: "Settings of H-1" }));
const field = (name: string) => dialog().getByRole("textbox", { name });
const enter = (name: string, value: string) => { fireEvent.change(field(name), { target: { value } }); fireEvent.blur(field(name)); };
const error = (code: string, params: Record<string, unknown>): EngineIssue =>
  ({ code, severity: "error", target: { kind: "unit", id: "H-1" }, message_key: `issues.${code}`, params } as unknown as EngineIssue);

describe("frame of the input windows (T1454)", () => {
  it("names the unit and its type and says in words what is missing", () => {
    renderWithApp(<Open issues={null} />, doc);
    expect(dialog().getByRole("heading", { name: "H-1" })).toBeVisible();
    expect(dialog().getByText(/Preheater/)).toBeVisible();
    expect(dialog().getAllByRole("tab")).toHaveLength(3);
    expect(dialog().getByRole("status")).toHaveTextContent("Temperature or Duty or Vapour fraction is missing");
  });

  it("shows every choice of which one is given, and a value in one empties the others", () => {
    renderWithApp(<Open issues={null} />, doc);
    enter("Temperature", "350");
    expect(observed().specs).toEqual({ temperature: { value: 350, unit: "K" } });
    expect(dialog().getByRole("status")).toHaveTextContent("Ready");
    enter("Vapour fraction", "0.5");
    expect(observed().specs).toEqual({ vapor_fraction: { value: 0.5, unit: "1" } });
    expect(field("Temperature")).toHaveValue("");
  });

  it("opens a stream from its arrow and connects a free port", () => {
    renderWithApp(<Open issues={null} />, doc);
    fireEvent.change(dialog().getByRole("combobox", { name: "Connect out to" }), { target: { value: JSON.stringify(["PROD-1", "in"]) } });
    expect(observed().streams[1]).toMatchObject({ from: { unit: "H-1", port: "out" }, to: { unit: "PROD-1", port: "in" } });
    fireEvent.click(dialog().getByRole("button", { name: "S1" }));
    expect(observed().settings).toEqual({ kind: "stream", id: "S1" });
  });

  it("goes from the bar to the missing input, in another section too", () => {
    const view = renderWithApp(<Open issues={[error("missing_spec", { spec: "temperature / duty / vapor_fraction" })]} />, doc);
    fireEvent.click(within(dialog().getByRole("status")).getByRole("button"));
    expect(field("Temperature")).toHaveFocus();
    view.unmount();
    renderWithApp(<Open issues={[error("missing_spec", { spec: "extra" })]} />, doc);
    fireEvent.click(within(dialog().getByRole("status")).getByRole("button"));
    expect(dialog().getByRole("tab", { selected: true })).toHaveTextContent("Sizing and more");
    expect(field("Extra")).toHaveFocus();
  });

  it("names a free port, turns pages with the arrow keys and closes with Escape", () => {
    renderWithApp(<Open issues={[error("unconnected_port", { port: "out" })]} />, doc);
    expect(dialog().getByRole("status")).toHaveTextContent("Not connected: out");
    fireEvent.keyDown(dialog().getByRole("tab", { selected: true }), { key: "ArrowRight" });
    expect(dialog().getByRole("tab", { selected: true })).toHaveTextContent("Results");
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(close).toHaveBeenCalled();
  });
});
