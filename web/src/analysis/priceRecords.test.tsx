import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { parseCosts, parseIndex, parseRates, readRecords, writeRecords, type PriceFile } from "./priceRows";

const doc = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;

it("reads rates, index values and costs, and names a bad row", () => {
  expect(parseRates("EUR 2024 1,08\n\nTRY\t2024-06\t0.03")).toEqual({ bad: null, rows: [{ currency: "EUR", date: "2024", value: 1.08 }, { currency: "TRY", date: "2024-06", value: 0.03 }] });
  expect(parseIndex("2023 797.9\n2024 about 800").bad).toBe(2);
  expect(parseCosts("Reactor vessel; 120000; EUR; 2019; quotation\nPump; 900; USD; 2020").rows[1]).toEqual({ name: "Pump", amount: 900, currency: "USD", date: "2020", source: "" });
  expect(parseCosts("Pump 900 USD 2020").bad).toBe(1);
});

it("saves records that it can open again, and refuses other files", () => {
  const records: PriceFile = { currency: "EUR", date: "2024", hours: 8000, costs: "", rates: "", indexName: "x", index: "2024 1", prices: { S1: { price: 2, currency: "EUR", per: "kg", date: "2023", source: "q" } } };
  expect(readRecords(writeRecords(records))).toEqual(records);
  for (const other of ["no", "{}", JSON.stringify(doc), JSON.stringify({ format: "opd-price-records", records: { ...records, prices: { S1: { price: "2" } } } })]) expect(readRecords(other)).toBeNull();
});

it("sends the records of the boundary streams and shows amounts per year (T245, T247)", async () => {
  const feed = doc.streams.find((s) => doc.units.find((u) => u.id === s.from.unit)?.type === "feed")!.id;
  const base = { currency: "EUR", date: "2020", exchange_rate: 1.14, exchange_from: "given", index_factor: 1.32, index_from: "given", source: "quote" };
  const q = (value: number) => ({ value, unit: "USD" });
  const result: AnalysisResult = { ok: true, issues: [], values: { revenue: q(0), material_cost: q(3e6), margin: q(-3e6) }, price_records: { currency: "USD", date: "2024", index: "My index",
    prices: [{ ...base, stream: feed, role: "feed", per: "t", amount: 400, converted: 601.9, yearly_quantity: 5000, yearly_amount: 3009600 }], costs: [{ ...base, name: "Reactor", amount: 1e5, converted: 150480 }] } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams: {}, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Prices and cost indexes" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const type = (label: string, value: string) => { const field = screen.getByLabelText(label); fireEvent.change(field, { target: { value } }); fireEvent.blur(field); };
  type("Date of the result", "2024");
  type(`Price of ${feed}`, "400");
  type(`Currency of ${feed}`, "EUR");
  type(`Per unit of ${feed}`, "t");
  type(`Date of ${feed}`, "2020");
  type(`Source of ${feed}`, "quote");
  type("Exchange rates", "EUR 2020 1.14");
  type("Name of the index", "My index");
  type("Values: date and index", "2020 500\n2024 660");
  type("Older cost estimates", "Reactor; 100000; EUR; 2020; quote");
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("region", { name: "Per year, in USD of 2024" })).toHaveTextContent("1.140 × 1.320");
  expect(screen.getByRole("region", { name: "Costs in USD of 2024" })).toHaveTextContent("150,480");
  expect(calculate.mock.calls[0][2]).toEqual({ target: { currency: "USD", date: "2024" }, operating_hours: 8000,
    prices: [{ stream: feed, price: 400, currency: "EUR", per: "t", date: "2020", source: "quote" }], costs: [{ name: "Reactor", amount: 100000, currency: "EUR", date: "2020", source: "quote" }],
    rates: [{ currency: "EUR", date: "2020", value: 1.14 }], index: { name: "My index", points: [{ date: "2020", value: 500 }, { date: "2024", value: 660 }] } });
});
