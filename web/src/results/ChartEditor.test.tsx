import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it } from "vitest";
import { useEngine } from "@/engine/EngineProvider";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun, type Profile, type RunResults } from "@/state/RunProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import { UnitSetProvider } from "@/units/UnitSetProvider";
import { ChartEditor } from "./ChartEditor";

const doc = { ...emptyFlowsheet("XY"), units: [{ id: "T-1", type: "distillation_column" }],
  components: [{ id: "benzene", name: "Benzene" }] };

beforeEach(async () => { await i18n.changeLanguage("en"); });

async function openProfile(profile: Profile) {
  const results: RunResults = { engine: "test", engine_version: "1", converged: true,
    streams: {}, units: { "T-1": {} }, profiles: { "T-1": profile } };
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], engine: "test", engine_version: "1", document: { results } } });
  function Fixture() {
    const { start, lastSuccess } = useRun();
    const { dispatch } = useFlowsheet();
    const { status } = useEngine();
    if (lastSuccess) return <>
      <ChartEditor request={{ source: { kind: "profile", unitId: "T-1" }, expected: profile }} close={() => {}} />
      <button onClick={() => dispatch({ type: "set_spec", id: "T-1", name: "pressure", quantity: { value: 120000, unit: "Pa" } })}>Edit input</button>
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
