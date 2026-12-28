import { useState } from "react";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import { renderWithApp } from "@/test/render";
import { NumberCell } from "./NumberCell";
import { NumberReadings } from "./NumberReading";
import { QuantityField } from "./QuantityField";

function Field() {
  const [value, setValue] = useState<number | undefined>(5);
  return <><QuantityField label="Flow" name="number" value={value} onCommit={(v) => setValue(v ?? undefined)} /><output>{value}</output></>;
}

describe("a number that can be read two ways (T1432)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); });

  it("says at the field how it was read, also after leaving it, until something else is typed", async () => {
    const user = userEvent.setup();
    renderWithApp(<Field />, emptyFlowsheet("t"));
    const field = screen.getByLabelText("Flow");
    expect(screen.queryByText(/^Read as/)).not.toBeInTheDocument();
    await user.clear(field);
    await user.type(field, "1,234");
    expect(screen.getByText("Read as 1.234, not as 1234.")).toBeInTheDocument();
    await user.tab();
    expect(field).toHaveValue("1.234");
    expect(document.querySelector("output")).toHaveTextContent("1.234");
    expect(screen.getByText("Read as 1.234, not as 1234.")).toBeInTheDocument();
    await user.type(field, "5");
    expect(screen.queryByText(/^Read as/)).not.toBeInTheDocument();
  });

  it("goes by the language of the app, in cells of a table too", async () => {
    const user = userEvent.setup();
    await i18n.changeLanguage("tr");
    renderWithApp(<NumberCell label="x" value={null} onCommit={() => {}} />, emptyFlowsheet("t"));
    await user.type(screen.getByLabelText("x"), "1,234");
    expect(screen.queryByText(/olarak okunur/)).not.toBeInTheDocument();
    await user.clear(screen.getByLabelText("x"));
    await user.type(screen.getByLabelText("x"), "1.234");
    expect(screen.getByText("1,234 olarak okunur, 1234 olarak değil.")).toBeInTheDocument();
  });

  it("names the numbers in rows of data", () => {
    renderWithApp(<NumberReadings text={"350 1,250\n360 2,500"} />, emptyFlowsheet("t"));
    expect(screen.getByRole("status")).toHaveTextContent("1,250 is read as 1.25, not as 1250. 1 more number is read this way.");
  });
});
