import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { renderWithApp } from "@/test/render";
import { SettingsWindow } from "../SettingsWindow";

const doc = (type: string): Flowsheet => ({ ...emptyFlowsheet("Heat"), units: [{ id: "U", type }, { id: "F-1", type: "feed" }],
  streams: type === "heat_exchanger" ? [{ id: "S-hot", from: { unit: "F-1", port: "out" }, to: { unit: "U", port: "hot_in" } }] : [] });
const Probe = () => <pre data-testid="unit">{JSON.stringify(useFlowsheet().doc.units[0])}</pre>;
const open = (type: string) => renderWithApp(<><SettingsWindow target={{ kind: "unit", id: "U" }} issues={null} onClose={() => {}} onTab={() => {}} /><Probe /></>, doc(type));
const specs = () => Object.keys(JSON.parse(screen.getByTestId("unit").textContent!).specs ?? {}).sort();
const field = (name: string) => screen.getByRole("dialog").querySelector<HTMLInputElement>(`[data-field="${name}"]`)!;
const enter = (name: string, value: string) => { fireEvent.change(field(name), { target: { value } }); fireEvent.blur(field(name)); };

describe("windows of heat and flash (T1456)", () => {
  it("keeps the two sides of an exchanger apart and takes one thermal value; U and A are one", () => {
    open("heat_exchanger");
    expect(screen.getByRole("rowheader", { name: "Streams" }).closest("tr")).toHaveTextContent("Hot sideS-hot → –Cold side– → –");
    enter("hot_pressure_drop", "1000");
    enter("hot_outlet_temperature", "350");
    enter("u_overall", "500");
    expect(specs()).toEqual(["hot_pressure_drop", "u_overall"]);
    enter("area", "20");
    expect(specs()).toEqual(["area", "hot_pressure_drop", "u_overall"]);
    enter("cold_outlet_temperature", "340");
    expect(specs()).toEqual(["cold_outlet_temperature", "hot_pressure_drop"]);
  });

  it.each(["heater", "flash", "three_phase_flash"])("%s takes one thermal condition and one pressure", (type) => {
    open(type);
    enter("temperature", "350");
    enter("vapor_fraction", "0.4");
    enter("pressure", "200000");
    enter("pressure_drop", "1000");
    expect(specs()).toEqual(["pressure_drop", "vapor_fraction"]);
    expect(screen.getByRole("status")).toHaveTextContent("Ready");
  });

  it("asks a decanter for nothing but its connections", () => {
    open("decanter");
    expect(field("temperature")).toBeVisible();
    expect(screen.getByRole("status")).toHaveTextContent("Ready");
  });
});
