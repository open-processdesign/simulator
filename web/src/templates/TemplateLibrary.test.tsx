import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import i18n from "@/i18n";
import { EXAMPLES } from "@/examples";
import { TemplateLibrary } from "./TemplateLibrary";

it.each(["en", "tr"])("filters and opens a separate project in %s", async lang => {
  await i18n.changeLanguage(lang);
  const open = vi.fn();
  const user = userEvent.setup();
  render(<TemplateLibrary open={open} />);
  await user.click(screen.getByText(lang === "en" ? "Process templates" : "Süreç şablonları"));
  expect(await screen.findAllByRole("listitem")).toHaveLength(EXAMPLES.length + Object.keys(import.meta.glob("../../../examples/templates/*.opd.json")).length);
  await user.selectOptions(screen.getByRole("combobox"), "separation");
  const search = screen.getByRole("searchbox");
  await user.type(search, "HDA");
  expect(screen.queryAllByRole("listitem")).toHaveLength(0);
  await user.clear(search);
  await user.type(search, lang === "en" ? "benzene-toluene-rigorous" : "kademeli kolon");
  expect(screen.getAllByRole("listitem")).toHaveLength(1);
  await user.click(screen.getByText(lang === "en" ? "Source and limits" : "Kaynak ve sınırlar"));
  expect(screen.getByText(/benzene-toluene-rigorous-column.opd.json#/)).toBeVisible();
  await user.click(screen.getByRole("button"));
  const source = EXAMPLES.find(e => e.file === "benzene-toluene-rigorous-column.opd.json")!.doc;
  expect(open).toHaveBeenCalledWith(source);
  expect(open.mock.calls[0][0]).not.toBe(source);
});
