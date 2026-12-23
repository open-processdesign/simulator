import { describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import type { EngineClient } from "@/engine/client";
import type { EngineResult } from "@/engine/bootstrap";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { ResultsPage } from "./ResultsPage";
import { RunButton } from "./RunButton";

const printed: string[] = [];
vi.mock("@/report/render", () => ({ printHtml: (html: string) => printed.push(html) }));

const doc: Flowsheet = {
  ...emptyFlowsheet("t"),
  components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }],
  units: [{ id: "FEED-1", type: "feed" }, { id: "H-1", type: "heater", specs: { outlet_temperature: { value: 400, unit: "K" } } }, { id: "PROD-1", type: "product" }],
  streams: [
    { id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "H-1", port: "in" } },
    { id: "S2", from: { unit: "H-1", port: "out" }, to: { unit: "PROD-1", port: "in" } },
  ],
};
const state = (T: number) => ({ temperature: { value: T, unit: "K" }, pressure: { value: 101325, unit: "Pa" }, molar_flow: { value: 10, unit: "mol/s" },
  vapor_fraction: { value: 1, unit: "1" }, mole_fractions: { benzene: 1 } });
const solved: EngineResult = { converged: true, engine: "reference", engine_version: "opd-reference 0.1", issues: [],
  document: { results: { engine: "reference", engine_version: "opd-reference 0.1", converged: true, streams: { S1: state(380), S2: state(400) },
    units: { "H-1": { duty: { value: 12000, unit: "W" } } } } } };

describe("datasheet button (T219)", () => {
  it("prints the datasheet of one unit from its result card", async () => {
    await i18n.changeLanguage("en");
    const user = userEvent.setup();
    window.location.hash = "#/results/units";
    renderWithApp(<><RunButton /><ResultsPage /></>, doc, (): EngineClient => ({ ...fakeEngine(), simulate: async () => ({ result: solved, ms: 1 }) }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    await user.click(await screen.findByRole("button", { name: "Datasheet of H-1" }));
    await waitFor(() => expect(printed).toHaveLength(1));
    expect(printed[0]).toContain("Equipment datasheet H-1");
    expect(printed[0]).toContain("Operating conditions");
    expect(printed[0].match(/class="sheet"/g)).toHaveLength(1);
  });
});
