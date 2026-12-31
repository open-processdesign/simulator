import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { EngineProvider } from "@/engine/EngineProvider";
import i18n from "@/i18n";
import { LANGUAGES } from "@/i18n/languages";
import { translationOf } from "@/i18n/locales";
import type { Flowsheet } from "@/opd/types";
import { BOOK_KEY, Documents, useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { fakeEngine } from "@/test/render";
import tools from "../../locales/tools.json";
import butanol from "../../../examples/butanol-water-decanter.opd.json";
import glycerol from "../../../validation/extractive-ethanol-glycerol-25.case.json";
import requests from "../../../validation/t1519/form-requests.json";
import { SequenceTool } from "./SequenceTool";
import type { SplitResult } from "./AzeotropeResult";

const q = (value: number, unit: string) => ({ value, unit });
const docs = { extractive: glycerol.document as Flowsheet, decanter: butanol as Flowsheet };
const candidate: SplitResult = { ok: true, status: "candidate", reason: "residue_screen_passed", issues: [], evidence: {} };
const refused: SplitResult = { ok: false, status: "refused", reason: "decanter_not_subcooled", issues: [],
  evidence: { boiling_tie_line: [q(0.058422, "1"), q(0.424219, "1")] } };
const choose = (name: string, value: string) => fireEvent.change(screen.getByLabelText(name), { target: { value } });

beforeEach(async () => { await i18n.changeLanguage("en"); localStorage.clear(); });

function Page() {
  const desk = useDocuments();
  return <><output>{useFlowsheet().doc.name}</output><output aria-label="Open documents">{desk?.book.sheets.length}</output><SequenceTool /></>;
}

function mount(mode: keyof typeof docs, ...answers: SplitResult[]) {
  const doc = docs[mode];
  const call = vi.fn(async (..._args: unknown[]) => answers.shift() as never);
  localStorage.setItem(BOOK_KEY, JSON.stringify({ docs: [doc], index: 0 }));
  const view = render(<EngineProvider create={() => ({ ...fakeEngine(), calculate: call })}><Documents><Page /></Documents></EngineProvider>);
  choose("Design method", "azeotrope");
  choose("Separation route", mode);
  choose("Feed from stream", doc.streams[0].id);
  const request = requests[mode];
  choose(mode === "extractive" ? "First product (overhead)" : "First product (light phase)", request.key);
  choose("Second product", mode === "extractive" ? "w" : "water");
  if (mode === "extractive") choose("Heavy solvent", requests.extractive.solvent);
  const enter = (key: string, value: number, index = 0) => {
    const field = view.container.querySelectorAll(`input[data-field="${key}"]`)[index];
    expect(field).toHaveValue("");
    fireEvent.change(field, { target: { value: String(value) } });
    fireEvent.blur(field);
  };
  const fill = () => {
    for (const [key, value] of Object.entries(request)) if (typeof value === "number") enter(key, value);
    request.columns.forEach((col, index) => Object.entries(col).forEach(([key, value]) => enter(key, value, index)));
  };
  return { call, fill };
}

async function check() {
  const button = screen.getByRole("button", { name: "Check feasibility" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
}

it.each(["extractive", "decanter"] as const)("sends the exact %s replay request with no prefilled design values", async (mode) => {
  const { call, fill } = mount(mode, candidate);
  expect(screen.getByText("Every design setting is required. Fill in the blank fields and check the entered values.")).toBeVisible();
  expect(screen.getByRole("button", { name: "Check feasibility" })).toBeDisabled();
  expect(call).not.toHaveBeenCalled();
  fill();
  await check();
  expect(await screen.findByText("Split possible at screening")).toBeVisible();
  expect(call.mock.calls[0][0]).toBe("azeotrope_split");
  expect(call.mock.calls[0][2]).toEqual(requests[mode]);
  expect(call).toHaveBeenCalledTimes(1);
});

it("shows the refusal and the boiling tie line before any solve", async () => {
  const { fill, call } = mount("decanter", refused);
  fill();
  await check();
  expect(await screen.findByText("Split refused by screening")).toBeVisible();
  expect(screen.getByText("The decanter temperature must be below the azeotrope’s boiling temperature.")).toBeVisible();
  expect(screen.getByText("0.058422 – 0.424219")).toBeVisible();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Solve split" })).not.toBeInTheDocument();
  expect(call).toHaveBeenCalledTimes(1);
});

it("shows solved values against limits and opens the result as a new document", async () => {
  const solved: SplitResult = { ...candidate, status: "solved", reason: "targets_and_balances_met",
    products: { butanol: { stream: "P1", molar_flow: q(40, "mol/s"), purity: q(0.999974, "1"), recovery: q(0.999887, "1") } },
    solved_recycle: q(139.765899, "mol/s"),
    document: { ...docs.decanter, units: [{ id: "C1", type: "stage_column" }], results: { units: { C1: { reboiler_duty: q(6900083, "W") } } } } };
  const { fill, call } = mount("decanter", candidate, solved);
  fill();
  await check();
  fireEvent.click(await screen.findByRole("button", { name: "Solve split" }));
  expect(await screen.findByText("0.999974 / ≥ 0.990000")).toBeVisible();
  expect(screen.getByText("Not validated")).toBeVisible();
  expect(screen.getByText("Recycle flow")).toBeVisible();
  expect(screen.getByText("C1 · Reboiler duty")).toBeVisible();
  expect(call.mock.calls[1][2]).toEqual({ ...requests.decanter, solve: true });
  fireEvent.click(screen.getByRole("button", { name: "Open as flowsheet" }));
  expect(await screen.findByText("Azeotrope split · 1-Butanol / Water")).toBeVisible();
  expect(screen.getByLabelText("Open documents")).toHaveTextContent("2");
});

it("has each new text in every language", () => {
  const { reasons, ...labels } = tools.azeotrope_form;
  for (const language of LANGUAGES.filter((lang) => lang !== "en" && lang !== "tr")) {
    const texts = translationOf(language).texts;
    for (const [english] of [...Object.values(labels), ...Object.values(reasons)]) {
      expect(texts?.[english], `${language}: ${english}`).toBeTruthy();
    }
  }
});
