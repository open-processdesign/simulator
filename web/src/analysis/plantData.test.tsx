import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { parsePlantTable } from "./plantTable";

const doc = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
const q = (value: number | null, unit = "K") => ({ value, unit });

it("reads one column per tag, or time, tag and value", () => {
  expect(parsePlantTable('\uFEFFTime;TI-1;"FI;1"\n24.12.2026 10:00;77,1;36\n24.12.2026 10:01;Bad;\n')).toEqual({
    time: ["24.12.2026 10:00", "24.12.2026 10:01"], tags: { "TI-1": ["77,1", "Bad"], "FI;1": ["36", null] } });
  expect(parsePlantTable("time,tag,value\n10:00,TI-1,77\n10:00,FI-1,36\n10:01,TI-1,78\n10:01,FI-1,37")).toEqual({
    time: ["10:00", "10:01"], tags: { "TI-1": ["77", "78"], "FI-1": ["36", "37"] } });
  expect(parsePlantTable("time,A,A\n1,2,3\n2,3,4")).toBeNull(); // the same name twice
  expect(parsePlantTable("hello\nworld\n!")).toBeNull();
});

it("maps tags, sends them with the time zone and shows plant against model (T321)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], values: {}, plant: { start: "2026-12-24T10:00:00+03:00", end: "2026-12-24T10:02:00+03:00", rows: 3, own_offsets: 0, date_order: null,
    series: { "TI-1": { time: [0, 60, 120], value: [350, 351, 350], unit: "K" } },
    tags: [{ tag: "TI-1", kind: "stream", id: "S1", quantity: "temperature", component: null, readings: 3, bad: 0, coverage: 1, mean: q(350.3), deviation: q(0.5), model: q(300), difference: q(50.3),
      drift: q(0), steady: true, agrees: false }] } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams: {}, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Plant data" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const text = "time;TI-1;FI-1;spare\n2026-12-24 10:00;77;36;1\n2026-12-24 10:01;78;36;1\n2026-12-24 10:02;77;36;1";
  fireEvent.change(document.querySelector('input[accept*="csv"]')!, { target: { files: [new File([text], "plant.csv")] } });
  const pick = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
  expect(await screen.findByText("3 rows, 3 tags")).toBeInTheDocument();
  const stream = doc.streams[0].id;
  pick("Belongs to TI-1", `stream:${stream}`);
  pick("Belongs to FI-1", `stream:${stream}`);
  pick("Quantity of FI-1", "mass_flow");
  pick("Unit of FI-1", "t/h");
  pick("Time zone of stamps without one", "180");
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("region", { name: "Plant against model" })).toHaveTextContent("Differs");
  expect(screen.getByRole("img", { name: "Record of TI-1" })).toBeInTheDocument();
  expect(calculate.mock.calls[0][2]).toEqual({ time: ["2026-12-24 10:00", "2026-12-24 10:01", "2026-12-24 10:02"], tags: { "TI-1": ["77", "78", "77"], "FI-1": ["36", "36", "36"] },
    mapping: [{ tag: "TI-1", kind: "stream", id: stream, quantity: "temperature", unit: "degC" }, { tag: "FI-1", kind: "stream", id: stream, quantity: "mass_flow", unit: "t/h" }],
    utc_offset: 180, hold: false });
});
