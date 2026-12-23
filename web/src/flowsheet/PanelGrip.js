import { jsx as _jsx } from "react/jsx-runtime";
import { useRef } from "react";
import { useTranslation } from "react-i18next";
import { clampPanel, setWorkspace, useWorkspace } from "@/state/workspace";
export function PanelGrip({ side }) {
    const { t } = useTranslation();
    const key = side === "left" ? "leftWidth" : "rightWidth";
    const width = useWorkspace()[key];
    const start = useRef(0);
    const move = (delta) => setWorkspace({ [key]: clampPanel(width + (side === "left" ? delta : -delta), side) });
    return _jsx("div", { role: "separator", "aria-orientation": "vertical", tabIndex: 0, className: "panel-grip", "aria-label": t("studio.resize") + " · " + t(`studio.${side}`), "aria-valuenow": width, "aria-valuemin": clampPanel(0, side), "aria-valuemax": clampPanel(600, side), onKeyDown: e => {
            if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
                e.preventDefault();
                move(e.key === "ArrowLeft" ? -16 : 16);
            }
        }, onPointerDown: e => { start.current = e.clientX; e.currentTarget.setPointerCapture(e.pointerId); }, onPointerMove: e => {
            if (!e.currentTarget.hasPointerCapture(e.pointerId))
                return;
            move(e.clientX - start.current);
            start.current = e.clientX;
        } });
}
