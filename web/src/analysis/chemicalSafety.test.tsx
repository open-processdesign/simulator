import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import type { PairRow } from "@/safety/record";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const base: Flowsheet = { ...emptyFlowsheet("t"), components: [{ id: "a", name: "Alpha", cas: "67-56-1" }, { id: "b", name: "Beta" }] };
function open(title: string, answer: object, doc = base) {
  const calculate = vi.fn(async (..._: unknown[]) => ({ ok: true, issues: [], ...answer }));
  renderWithApp(<AnalysisPage />, doc, (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: title }));
  return { last: () => calculate.mock.lastCall?.[2] as { records: Record<string, unknown>[] } };
}
const type = (label: string, value: string) => {
  const input = screen.getByLabelText(label);
  fireEvent.change(input, { target: { value } });
  fireEvent.blur(input);
};

it("sends a data sheet only when it is complete (T261)", async () => {
  const sheet = { cas: "67-56-1", revision_date: "2020-01-01", old: true, url: "https://example.org/a.pdf" };
  const { last } = open("Safety data sheets", { components: [{ component: "a", cas: "67-56-1", sheets: [sheet], newest_revision: "2020-01-01" }, { component: "b", cas: null, sheets: [], newest_revision: null }] });
  expect(screen.getByText(/no record can be linked: Beta/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Add a data sheet" }));
  expect(screen.getByText("incomplete, not checked")).toBeInTheDocument();
  await waitFor(() => expect(last().records).toEqual([]));
  for (const [label, value] of [["Supplier", "S"], ["Language", "en"], ["Version", "1"], ["Country or region", "EU"], ["Revision date", "2020-01-01"], ["Web address (https) or file name", "https://example.org/a.pdf"]]) type(label, value);
  await waitFor(() => expect(last().records).toEqual([{ cas: "67-56-1", supplier: "S", product_name: "Alpha", language: "en", jurisdiction: "EU", version: "1", revision_date: "2020-01-01", url: "https://example.org/a.pdf" }]));
  const overview = within(await screen.findByRole("region", { name: "By component" }));
  expect(overview.getByText("old")).toBeInTheDocument();
  expect(overview.getByRole("link")).toHaveAttribute("href", "https://example.org/a.pdf");
  expect(overview.getByText("no data sheet")).toBeInTheDocument();
});

it("shows the GHS classes by region and where they differ (T262)", async () => {
  const row = (jurisdiction: string, category: string) => ({ cas: "67-56-1", jurisdiction, hazard_class: "Flammable liquids", category, h_code: "H225", pictogram: "GHS02", signal_word: "danger", source: "List", date: "2024-01-01" });
  const doc: Flowsheet = { ...base, safety: { chemicals: { hazards: [row("EU", "2"), row("US", "3")] } } };
  open("GHS classes", { jurisdictions: ["EU", "US"], components: [{ component: "a", by_jurisdiction: { EU: [row("EU", "2")], US: [row("US", "3")] } }],
    disagreements: [{ component: "a", hazard_class: "Flammable liquids", jurisdictions: ["EU", "US"], kind: "classification" }] }, doc);
  expect(await screen.findByText(/EU \/ US, different category/)).toBeInTheDocument();
});

it("counts a pair as reviewed only with a name and a date (T263)", async () => {
  const pair: PairRow = { kind: "component", pair: ["a", "b"], result: "incompatible", hazard_text: "Heat", evidence: { source: "Book", date: "2024-01-01" }, review: { status: "unreviewed", name: null, date: null } };
  const gone: PairRow = { ...pair, pair: ["a", "deleted"] };
  const cell = { status: "unreviewed", result: null };
  const { last } = open("Chemical compatibility", { components: ["a", "b"], matrix: { a: { a: null, b: cell }, b: { a: cell, b: null } }, missing_composition: [] }, { ...base, safety: { chemicals: { pairs: [gone, pair] } } });
  fireEvent.click(await screen.findByRole("button", { name: "Beta + Alpha" }));
  expect(last().records).toHaveLength(1);
  fireEvent.click(screen.getByRole("button", { name: "Edit" }));
  type("Reviewed by", "R");
  await waitFor(() => expect(last().records[0].review).toEqual({ status: "unreviewed", name: "R", date: null }));
  type("Date of the review", "2024-02-01");
  await waitFor(() => expect(last().records[0].review).toEqual({ status: "reviewed", name: "R", date: "2024-02-01" }));
});
