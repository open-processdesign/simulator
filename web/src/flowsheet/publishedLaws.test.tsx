import { fireEvent, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet, type Component } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import PublishedLaws from "./PublishedLaws";

// Numbers below only exercise the screen; real laws come from the engine.
const record = {
  id: "example", components: { "1-1-1": "acid", "2-2-2": "ester", "3-3-3": "water" }, stoichiometry: { "1-1-1": -2, "2-2-2": 1 }, phase: "liquid", catalyst: "Resin", conditions: "Dry resin.",
  validity: { temperature: [340.4, 380] }, source: { publisher: "Example publisher", year: 2000, url: "https://example.org/a.pdf" },
  reaction: { stoichiometry: { "1-1-1": -2, "2-2-2": 1 }, k0: 0.5, Ea: 40000, orders: { "1-1-1": 1 }, reverse: { k0: 0.1, Ea: 1, orders: { "2-2-2": 1 } }, adsorption: { terms: [{ K0: 1, dH: -5, orders: { "3-3-3": 1 } }], exponent: 2 } },
};
const component = (id: string, cas: string) => ({ id, cas, name: id }) as unknown as Component;
const all = [component("A", "1-1-1"), component("B", "2-2-2"), component("W", "3-3-3")];

function open(components: Component[], onAdd = vi.fn()) {
  const calculate = async () => ({ ok: true, issues: [], records: [record] });
  renderWithApp(<PublishedLaws components={components} onAdd={onAdd} />, emptyFlowsheet("x"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  return onAdd;
}

it("puts a published law into the reactor with the ids of the flowsheet (T220)", async () => {
  const onAdd = open(all);
  expect(await screen.findByRole("option", { name: "2 acid → ester (2000)" })).toBeInTheDocument();
  expect(screen.getByText(/Resin, 340 to 380 K\. Dry resin\./)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Example publisher, 2000" })).toHaveAttribute("href", record.source.url);
  fireEvent.click(screen.getByRole("button", { name: "Add this rate law" }));
  expect(onAdd).toHaveBeenCalledWith({
    stoichiometry: { A: -2, B: 1 }, k0: 0.5, Ea: 40000, orders: { A: 1 }, reverse: { k0: 0.1, Ea: 1, orders: { B: 1 } },
    adsorption: { terms: [{ K0: 1, dH: -5, orders: { W: 1 } }], exponent: 2 },
  }, "liquid");
});

it("offers no law when a substance of its adsorption terms is missing (T220)", async () => {
  open(all.slice(0, 2));
  expect(await screen.findByText(/No published rate law has all its substances/)).toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});
