import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { expect, it } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import { renderWithApp } from "@/test/render";
import { fromCurve, passingSize, validSizes, type Sizes } from "./particleSizes";
import { PsdEditor } from "./PsdEditor";

it("makes size classes the engine accepts, with the asked median or 63.2 % size", () => {
  const normal = fromCurve("lognormal", 1e-4, 2), rrsb = fromCurve("rrsb", 1e-4, 1.5);
  for (const psd of [normal, rrsb]) expect(validSizes(psd)).toEqual(psd);
  expect(passingSize(normal, 0.5) / 1e-4).toBeCloseTo(1, 2);
  expect(passingSize(normal, 0.8413) / 2e-4).toBeCloseTo(1, 1);
  expect(passingSize(rrsb, 1 - Math.exp(-1)) / 1e-4).toBeCloseTo(1, 1);
});

it("refuses shares that fall, repeat a size or do not end at one", () => {
  const ok = [{ size: 2e-5, passing: 1 }, { size: 1e-5, passing: 0.4 }];
  expect(validSizes(ok)!.map((r) => r.size)).toEqual([1e-5, 2e-5]);
  for (const bad of [[{ size: 1e-5, passing: 0.4 }], [...ok, { size: 3e-5, passing: 0.9 }], [...ok, { size: 2e-5, passing: 1 }], [{ size: 0, passing: 1 }], [{ size: 1e-5 }]]) expect(validSizes(bad)).toBeNull();
});

it("fills the sizes from a curve and keeps a wrong row out of the process (T433)", async () => {
  await i18n.changeLanguage("en");
  let now: Sizes | undefined;
  const Host = () => { const [psd, setPsd] = useState<Sizes | undefined>(); now = psd; return <PsdEditor psd={psd} onChange={setPsd} />; };
  const user = userEvent.setup();
  renderWithApp(<Host />, emptyFlowsheet("Sizes"));
  await user.click(screen.getByText("Particle sizes: not given"));
  await user.click(screen.getByRole("button", { name: "Fill in" }));
  expect(now).toHaveLength(16);
  screen.getByText(/d10 .* d50 .* d90 .* µm/);
  const last = screen.getByLabelText(/Finer than this size.* 16/);
  await user.clear(last);
  await user.type(last, "0.5{Enter}");
  screen.getByText(/Not used yet/);
  expect(now![15].passing).toBe(1);
});
