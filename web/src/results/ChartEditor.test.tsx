import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it } from "vitest";
import { useEngine } from "@/engine/EngineProvider";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { parseDocument } from "@/state/persistence";
import { useRun, type Profile, type RunResults } from "@/state/RunProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import { UnitSetProvider } from "@/units/UnitSetProvider";
import { useState } from "react";
import { captureChartAnalysis } from "./chartAnalysis";
import { ChartEditor } from "./ChartEditor";

const doc = { ...emptyFlowsheet("XY"), units: [{ id: "T-1", type: "distillation_column" }],
  components: [{ id: "benzene", name: "Benzene" }] };

beforeEach(async () => { await i18n.changeLanguage("en"); });

async function openProfile(profile: Profile) {
  const results: RunResults = { engine: "test", engine_version: "1", converged: true,
    streams: {}, units: { "T-1": {} }, profiles: { "T-1": profile } };
  let runs = 0;
  const simulate = async () => {
    const current = runs++ === 0 ? results : { ...results, profiles: {
      "T-1": { ...profile, series: { ...profile.series,
        temperature: { unit: "K", values: profile.axis.values.map(() => 333.15) } } },
    } };
    return { ms: 1, result: { converged: true, issues: [], engine: "test", engine_version: "1", document: { results: current } } };
  };
  function Fixture() {
    const { start, lastSuccess, runStatus } = useRun();
    const { doc: open, dispatch } = useFlowsheet();
    const { status } = useEngine();
    if (lastSuccess) return <>
      <ChartEditor request={{ source: { kind: "profile", unitId: "T-1" }, expected: profile }} close={() => {}} />
      <button onClick={() => dispatch({ type: "set_spec", id: "T-1", name: "pressure", quantity: { value: 120000, unit: "Pa" } })}>Edit input</button>
      <button onClick={() => void start()}>Run again</button>
      <button onClick={() => dispatch({ type: "remove_unit", id: "T-1" })}>Remove column</button>
      <output data-testid="run-status">{runStatus}</output>
      <output data-testid="saved-document">{JSON.stringify(open)}</output>
    </>;
    return <button disabled={status.state !== "ready"} onClick={() => void start()}>Run fixture</button>;
  }
  renderWithApp(<UnitSetProvider initial="METRIC"><Fixture /></UnitSetProvider>, doc, () => ({ ...fakeEngine(), simulate }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Run fixture" })).toBeEnabled());
  await act(async () => { screen.getByRole("button", { name: "Run fixture" }).click(); });
  return within(await screen.findByRole("dialog", { name: "Create chart" }));
}

it("preserves engine stage order and units, exposes gaps, reads points, and refuses unlike dimensions", async () => {
  const user = userEvent.setup();
  const dialog = await openProfile({
    axis: { name: "stage", unit: "1", values: [1, 2, 3, 4, 5] },
    series: {
      temperature: { unit: "K", values: [353.15, 363.15, NaN, 373.15, 383.15] },
      x_benzene: { unit: "1", values: [0.9, 0.7, 0, 0.3, 0.1] },
    },
  });
  const svg = dialog.getByRole("img");
  expect(svg.querySelectorAll("polyline")).toHaveLength(2);
  expect([...svg.querySelectorAll("polyline")].map(line => line.getAttribute("points")!.split(" ").length)).toEqual([2, 2]);
  const slider = dialog.getByRole("slider");
  fireEvent.change(slider, { target: { value: "2" } });
  expect(slider).toHaveAttribute("aria-valuetext", expect.stringContaining("Stage 4"));
  await user.click(dialog.getByText("Show table", { exact: true }));
  const rows = dialog.getAllByRole("row");
  expect(rows[0]).toHaveTextContent("StageTemperature [°C]");
  expect(rows.map(row => row.textContent)).toEqual(["StageTemperature [°C]", "180", "290", "3–", "4100", "5110"]);
  await user.click(dialog.getByRole("checkbox", { name: "x Benzene [–]" }));
  expect(dialog.getByRole("status")).toHaveTextContent("Incompatible Y quantities");
  expect(dialog.queryByRole("img")).toBeNull();
  await user.click(dialog.getByRole("checkbox", { name: "Temperature [°C]" }));
  await user.click(dialog.getByRole("button", { name: "Create chart" }));
  expect(dialog.getByRole("button", { name: "Edit" })).toBeVisible();
  expect(dialog.getByRole("img")).toHaveTextContent("x Benzene [–]");
  // Simulate an edit arriving while the dialog is open.
  fireEvent.click(screen.getByText("Edit input"));
  expect(dialog.getByRole("status")).toHaveTextContent("No current result");
  expect(dialog.queryByRole("img")).toBeNull();
});

it("marks one stage without a line and keeps its actual stage number", async () => {
  const dialog = await openProfile({
    axis: { name: "stage", unit: "1", values: [7] },
    series: { temperature: { unit: "K", values: [353.15] } },
  });
  const svg = dialog.getByRole("img");
  expect(svg.querySelectorAll("polyline")).toHaveLength(0);
  expect(svg.querySelector("circle")).toBeInTheDocument();
  expect(svg).toHaveTextContent("7");
  expect(dialog.getByText(/Stage 7.*80/)).toBeVisible();
});

it("rejects log zero, keeps a distinct right axis, and separates a pin from the live definition", async () => {
  const user = userEvent.setup();
  const dialog = await openProfile({
    axis: { name: "stage", unit: "1", values: [1, 2, 3] },
    series: {
      temperature: { unit: "K", values: [353.15, 363.15, 373.15] },
      x_benzene: { unit: "1", values: [0.9, 0, 0.1] },
    },
  });
  await user.click(dialog.getByRole("checkbox", { name: /^Y₂ x Benzene/ }));
  await user.click(dialog.getByText("Chart format"));
  // The secondary axis fieldset is inside the formatting disclosure.
  const format = within(dialog.getByText("Chart format").parentElement!);
  const log = within(format.getByRole("group", { name: "Y₂" })).getByRole("checkbox", { name: "Logarithmic" });
  await user.click(log);
  expect(dialog.getByRole("status")).toHaveTextContent("Y₂ has 1 zero or negative values");
  expect(dialog.queryByRole("img")).toBeNull();
  await user.click(log);
  expect(dialog.getByRole("checkbox", { name: /^Y₂ x Benzene/ })).toBeChecked();
  await user.type(dialog.getByRole("textbox", { name: "Chart name" }), "Column check");
  await user.click(dialog.getByRole("button", { name: "Pin this run" }));
  expect(screen.getByTestId("run-status")).toHaveTextContent("solved");
  const parsed = parseDocument(screen.getByTestId("saved-document").textContent!);
  expect(parsed.ok && parsed.doc.drawing?.charts?.definitions[0]).toMatchObject({ name: "Column check", units: "METRIC", y2: ["x_benzene"] });
  expect(parsed.ok && parsed.doc.drawing?.charts?.pinned["chart-1"].fields[1].values).toEqual([80, 90, 100]);
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Run again" })); });
  expect(dialog.getByRole("slider")).toHaveAttribute("aria-valuetext", expect.stringContaining("80"));
  await user.click(dialog.getByRole("button", { name: "Live chart" }));
  expect(dialog.getByRole("slider")).toHaveAttribute("aria-valuetext", expect.stringContaining("60"));
  await user.click(dialog.getByRole("button", { name: "Add to report" }));
  expect(dialog.getByRole("button", { name: "Remove from report selection" })).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Remove column" }));
  expect(dialog.getByRole("status")).toHaveTextContent("Source unavailable (T-1). Choose a new source.");
  expect(dialog.queryByRole("img")).toBeNull();
});

it("lists unavailable sources and uses the phase run's condition, order, basis, and original numeric columns", async () => {
  const user = userEvent.setup();
  const phaseDoc = { ...doc, components: [...doc.components, { id: "toluene", name: "Toluene" }] };
  function Fixture() {
    const { document } = useRun();
    const [open, setOpen] = useState(false);
    return open ? <ChartEditor close={() => setOpen(false)} /> : <button onClick={() => {
      const publish = captureChartAnalysis(document, phaseDoc, { kind: "phase", type: "txy",
        pair: ["toluene", "benzene"], constant: 101325 });
      publish({ ok: true, issues: [], columns: {
        x: { unit: "1", values: [0, 0.5, 1] }, bubble: { unit: "K", values: [350, 370, 390] },
        y: { unit: "1", values: [0, 0.3, 1] }, dew: { unit: "K", values: [350, 380, 390] },
      } });
      setOpen(true);
    }}>Open gallery</button>;
  }
  renderWithApp(<UnitSetProvider initial="SI"><Fixture /></UnitSetProvider>, phaseDoc, fakeEngine);
  await user.click(screen.getByRole("button", { name: "Open gallery" }));
  const dialog = within(await screen.findByRole("dialog", { name: "Create chart" }));
  expect(dialog.getByRole("option", { name: /Pump and system curve.*Calculate/ })).toBeInTheDocument();
  expect(dialog.getByRole("option", { name: /Profiles of T-1.*No current result/ })).toBeInTheDocument();
  await user.selectOptions(dialog.getByRole("combobox", { name: "Source" }),
    dialog.getByRole("option", { name: /Phase diagram.*txy.*toluene.*benzene/ }));
  expect(dialog.getByText(/101325 Pa.*Toluene \/ Benzene/)).toHaveTextContent(/Molar/i);
  expect(dialog.getByRole("img").querySelectorAll("polyline")).toHaveLength(2);
  await user.click(dialog.getByText("Show table", { exact: true }));
  expect(dialog.getAllByRole("row")[2]).toHaveTextContent("0.5370380");
});
