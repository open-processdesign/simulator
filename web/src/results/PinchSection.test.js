import { jsx as _jsx } from "react/jsx-runtime";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import i18n from "@/i18n";
import { renderWithApp } from "@/test/render";
import { PinchSection } from "./PinchSection";
it("updates the pinch targets when the approach or included duties change", async () => {
    await i18n.changeLanguage("en");
    const user = userEvent.setup();
    renderWithApp(_jsx(PinchSection, { loads: [
            { id: "H/hot", unitId: "H", side: "hot", low: 300, high: 400, duty: 100 },
            { id: "C/cold", unitId: "C", side: "cold", low: 280, high: 380, duty: 150 },
        ] }));
    const approach = screen.getByRole("spinbutton", { name: /Minimum temperature approach/ });
    await user.clear(approach);
    await user.type(approach, "40");
    expect(screen.getByText("70 W")).toBeInTheDocument();
    expect(screen.getByText("20 W")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Hot and cold composite curves" })).toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: /C.*Cold/ }));
    expect(screen.getByText("Select at least one hot and one cold duty.")).toBeInTheDocument();
    expect(screen.queryByRole("img")).toBeNull();
});
