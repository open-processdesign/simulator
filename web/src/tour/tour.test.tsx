import { beforeEach, describe, expect, it } from "vitest";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import { App } from "@/App";
import { EXAMPLES } from "@/examples";
import { emptyFlowsheet } from "@/opd/types";
import { BOOK_KEY, Documents } from "@/state/Documents";
import { UnitSetProvider } from "@/units/UnitSetProvider";
import { renderWithApp } from "@/test/render";
import { START_TOUR, TOUR_KEY, TOUR_STEPS } from "./Tour";

const flashName = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc.name;

describe("first-run tour (T134)", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
    window.localStorage.clear();
    window.location.hash = "";
  });

  it("offers the tour once on an empty process and remembers a skip", async () => {
    const user = userEvent.setup();
    const { unmount } = renderWithApp(<App />);
    expect(screen.getByRole("dialog", { name: "New here?" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Skip" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(window.localStorage.getItem(TOUR_KEY)).toBe("skipped");
    unmount();
    renderWithApp(<App />);
    expect(screen.queryByRole("dialog", { name: "New here?" })).not.toBeInTheDocument();
  });

  it("walks through the views on the flash-drum example and highlights each part", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />);
    await user.click(screen.getByRole("button", { name: "Start the tour" }));
    expect(screen.getByRole("textbox", { name: "Process name" })).toHaveValue(flashName);
    expect(screen.getByRole("dialog", { name: "The flowsheet" })).toBeInTheDocument();
    expect(screen.getByText("Step 1 of 5")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => expect(window.location.hash).toBe("#/components"));
    await act(async () => { window.dispatchEvent(new HashChangeEvent("hashchange")); });
    await waitFor(() => expect(document.querySelector("[data-tour-active]")?.getAttribute("data-tour")).toBe("components"));

    await user.click(screen.getByRole("button", { name: "Next" }));
    await user.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => expect(document.querySelector("[data-tour-active]")?.getAttribute("data-tour")).toBe("run"));
    await user.click(screen.getByRole("button", { name: "Back" }));
    expect(screen.getByRole("dialog", { name: "Property method" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next" }));
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText(`Step ${TOUR_STEPS.length} of ${TOUR_STEPS.length}`)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Finish" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(window.localStorage.getItem(TOUR_KEY)).toBe("done");
    expect(document.querySelector("[data-tour-active]")).toBeNull();
  });

  it("can be started again from the File menu, in Turkish too", async () => {
    window.localStorage.setItem(TOUR_KEY, "done");
    await i18n.changeLanguage("tr");
    const user = userEvent.setup();
    renderWithApp(<App />);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Dosya" }));
    await user.click(screen.getByRole("menuitem", { name: "Tanıtım turunu başlat" }));
    expect(screen.getByRole("dialog", { name: "Yeni misiniz?" })).toBeInTheDocument();
  });

  it("keeps the open process and shows the example in a tab of its own", async () => {
    window.localStorage.setItem(TOUR_KEY, "done");
    const mine = { ...emptyFlowsheet("Mine"), components: [{ id: "water", name: "water", cas: "7732-18-5" }] };
    window.localStorage.setItem(BOOK_KEY, JSON.stringify({ docs: [mine], index: 0 }));
    const user = userEvent.setup();
    render(<UnitSetProvider><Documents><App /></Documents></UnitSetProvider>);
    act(() => { window.dispatchEvent(new Event(START_TOUR)); });
    await user.click(screen.getByRole("button", { name: "Start the tour" }));
    expect(screen.getByText("Step 1 of 5")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Process name" })).toHaveValue(flashName);
    expect(screen.getByRole("tab", { name: /Mine/ })).toBeInTheDocument();
  });
});
