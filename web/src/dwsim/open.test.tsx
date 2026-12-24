import { expect, it } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { EngineProvider } from "@/engine/EngineProvider";
import i18n from "@/i18n";
import { Documents, DocumentTabs } from "@/state/Documents";
import { fakeEngine } from "@/test/render";
import { bytes, LOOP } from "./sample";

it("opens a DWSIM file in a tab of its own and lists what to check", async () => {
  await i18n.changeLanguage("en");
  localStorage.clear();
  const { container } = render(<EngineProvider create={() => fakeEngine()}><Documents><DocumentTabs /></Documents></EngineProvider>);
  const picker = container.querySelector<HTMLInputElement>("input[type=file]")!;
  expect(picker.accept).toContain(".dwxmz");
  const file = (data: Uint8Array, name: string) => Object.assign(new File([], name), { arrayBuffer: async () => data.slice().buffer });
  fireEvent.change(picker, { target: { files: [file(bytes(LOOP), "Loop.dwxml"), file(bytes("junk"), "Bad.dwxmz")] } });
  const dialog = await screen.findByRole("dialog", { name: "Opened from DWSIM" });
  expect(within(dialog).getByText(/ADJ-1/).closest("li")).toHaveTextContent("left out");
  expect(screen.getByRole("tab", { name: "Loop" })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("alert")).toHaveTextContent("Bad.dwxmz is not a flowsheet saved by DWSIM");
  fireEvent.click(within(dialog).getByRole("button", { name: "Go to the flowsheet" }));
});
