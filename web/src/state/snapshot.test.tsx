import { useEngine } from "@/engine/EngineProvider";
import { act, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { useExports } from "@/components/useExports";
import { Dock } from "@/flowsheet/Dock";
import { SidePanel } from "@/flowsheet/SidePanel";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import { buildReport } from "@/report/model";
import { ResultsPage } from "@/results/ResultsPage";
import * as csv from "@/results/csv";
import { fakeEngine, renderWithApp } from "@/test/render";
import { UnitSetProvider, useUnits } from "@/units/UnitSetProvider";
import { useFlowsheet } from "./FlowsheetProvider";
import { useRun, type RunResults } from "./RunProvider";
import { balanceLimits } from "./balanceLimits";
import { fresh } from "./runIdentity";
import { snapshot } from "./snapshot";
import { DEFAULT_WORKSPACE, setWorkspace } from "./workspace";

const doc = { ...emptyFlowsheet("Test"), components: [{ id: "water", name: "Water" }],
  units: [{ id: "P", type: "pump" }, { id: "H", type: "heater" }],
  streams: [{ id: "S", from: { unit: "P", port: "out" }, to: { unit: "H", port: "in" } }] };
const results: RunResults = {
  engine: "test", engine_version: "test", converged: true,
  streams: { S: { temperature: { value: 304, unit: "K" } } },
  units: { P: { power: { value: 12500, unit: "W" } }, H: { duty: { value: 25000, unit: "W" } } },
  balance: { units: {}, overall: {}, components: {} },
};

it("uses one metric source across views and output, then revokes captured exports on an edit", async () => {
  await i18n.changeLanguage("en");
  window.location.hash = "#/results/units";
  setWorkspace({ ...DEFAULT_WORKSPACE, dockTab: "units", sideTab: "results" });
  let state!: ReturnType<typeof useRun>;
  let data!: ReturnType<typeof useFlowsheet>;
  let output!: ReturnType<typeof useExports>;
  let units!: ReturnType<typeof useUnits>;
  function Probe() {
    state = useRun();
    data = useFlowsheet();
    output = useExports();
    units = useUnits();
    return <button disabled={useEngine().status.state !== "ready"} onClick={() => void state.start()}>start</button>;
  }
  const simulate = vi.fn(async () => ({ ms: 1, result: { converged: true, issues: [], engine: "test", engine_version: "test", balance_limits: { mass: 0.0001, energy: 0.001 }, document: { results } } }));
  renderWithApp(<UnitSetProvider initial="METRIC">
    <Probe />
    <div data-testid="drawer"><Dock issues={[]} /></div>
    <div data-testid="inspector"><SidePanel selection={{ kind: "unit", id: "P" }} issues={[]} onDeleted={() => {}} /></div>
    <div data-testid="page"><ResultsPage /></div>
  </UnitSetProvider>, doc, () => ({ ...fakeEngine(), simulate }));
  await waitFor(() => expect(screen.getByText("start")).toBeEnabled());
  await act(async () => { screen.getByText("start").click(); });
  await waitFor(() => expect(output).toBeTruthy());
  for (const id of ["drawer", "inspector", "page"]) {
    const area = within(screen.getByTestId(id));
    expect(area.getByText("12.50")).toBeVisible();
    expect(area.getAllByText("kW").length).toBeGreaterThan(0);
  }
  const full = state.snapshot.full!;
  expect(balanceLimits.get(full.results.balance!)).toEqual({ mass: 0.0001, energy: 0.001 });
  expect(JSON.parse(JSON.stringify(full.results.balance))).toEqual({ units: {}, overall: {}, components: {} });
  expect(buildReport(full.doc, full.results, [], i18n.t, units, "en").units[0].table.rows[0].slice(1)).toEqual(["12.50", "kW"]);
  expect(csv.resultsCsv(full.doc, full.results, { ...units, separator: ",", decimal: ".", label: k => k })).toContain("12.5,kW");
  const captured = output!;
  const old = state.lastSuccess!;
  expect(snapshot(doc, { ...old.identity, id: 99 }, old, old, fresh).full).toBeNull();
  expect(snapshot(doc, old.identity, { ...old, results: { ...results } }, old, fresh).full).toBeNull();
  const save = vi.spyOn(csv, "downloadBlob").mockImplementation(() => {});
  const refusal = vi.fn();
  window.addEventListener("opd-export-refused", refusal);
  try {
    const pending = captured.excel();
    act(() => data.dispatch({ type: "set_spec", id: "H", name: "duty", quantity: { value: 30000, unit: "W" } }));
    await pending;
    expect(save).not.toHaveBeenCalled();
    expect(refusal).toHaveBeenCalledWith(expect.objectContaining({ detail: i18n.t("xlsx.changed") }));
  } finally {
    save.mockRestore();
    window.removeEventListener("opd-export-refused", refusal);
  }
  expect(state.snapshot.objects?.units).toEqual({ P: results.units.P });
  expect(state.snapshot.objects?.balance).toBeUndefined();
  expect(state.snapshot.full).toBeNull();
  expect(output).toBeNull();
  const url = vi.spyOn(csv, "downloadCsv").mockImplementation(() => {});
  try {
    captured.csv();
    expect(url).not.toHaveBeenCalled();
  } finally { url.mockRestore(); }
});
