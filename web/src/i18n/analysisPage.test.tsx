import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "@/App";
import { renderWithApp } from "@/test/render";
import i18n from "./index";
import { LOCALES } from "./locales";
import { outsideAnalysis, sharedAnalysisKeys, splitAnalysis } from "./analysisSplit";


afterEach(async () => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it("waits on a direct tool link, waits again on a language change, and retries a failed download", async () => {
  const shared = sharedAnalysisKeys(LOCALES.en, outsideAnalysis("src"));
  const en = splitAnalysis(LOCALES.en, shared);
  const tr = splitAnalysis(LOCALES.tr, shared);
  for (const [language, { start }] of Object.entries({ en, tr })) {
    i18n.removeResourceBundle(language, "translation");
    i18n.addResourceBundle(language, "translation", start);
  }
  let english!: (response: Response) => void;
  let turkish!: (response: Response) => void;
  const fetch = vi.fn().mockReturnValueOnce(new Promise<Response>((resolve) => { english = resolve; }))
    .mockReturnValueOnce(new Promise<Response>((resolve) => { turkish = resolve; }))
    .mockResolvedValueOnce(Response.json(tr.later));
  vi.stubGlobal("fetch", fetch);
  vi.spyOn(console, "error").mockImplementation(() => {});

  window.location.hash = "#/analysis/vessel";
  renderWithApp(<App />);
  const main = within(screen.getByRole("main"));
  expect(main.getByRole("status")).toHaveTextContent(LOCALES.en.run.opening);
  expect(main.queryByRole("heading")).toBeNull();
  expect(fetch).toHaveBeenCalledWith("/@opd-analysis-texts/en");
  await act(async () => english(Response.json(en.later)));
  expect(await main.findByRole("heading", { name: LOCALES.en.analysis.vessel.title })).toBeVisible();
  expect(main.getByText(LOCALES.en.analysis.vessel.intro)).toBeVisible();

  await act(async () => { fireEvent.change(screen.getByLabelText(LOCALES.en.shell.language), { target: { value: "tr" } }); });
  expect(fetch).toHaveBeenCalledWith("/@opd-analysis-texts/tr");
  expect(await main.findByRole("status")).toHaveTextContent(LOCALES.tr.run.opening);
  expect(main.queryByText("analysis.vessel.intro")).toBeNull();
  await act(async () => turkish(new Response(null, { status: 503 })));
  expect(await main.findByRole("alert")).toHaveTextContent(LOCALES.tr.crash.view_title);
  await act(async () => { fireEvent.click(main.getByRole("button", { name: LOCALES.tr.crash.retry })); });
  expect(await main.findByText(LOCALES.tr.analysis.vessel.intro)).toBeVisible();
  expect(fetch).toHaveBeenCalledTimes(3);
});
