import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { ArrowLeft, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { CATEGORIES, UNITS } from "./catalog";
import { Tile } from "./Palette";
const fits = (filter, u) => filter === "any" || (u.inlets.length > 0 && (filter === "inlet" || u.outlets.length > 0));
/** Right-click menu of a unit, a stream or the empty flowsheet (T169). */
export function ContextMenu({ menu, onClose }) {
    const { t } = useTranslation();
    const root = useRef(null);
    const [picking, setPicking] = useState(null);
    const [at, setAt] = useState({ left: menu.x, top: menu.y });
    // Keep the whole menu inside the window, also after it changes size.
    useLayoutEffect(() => {
        const box = root.current.getBoundingClientRect();
        setAt({
            left: Math.max(4, Math.min(menu.x, window.innerWidth - box.width - 4)),
            top: Math.max(4, Math.min(menu.y, window.innerHeight - box.height - 4)),
        });
        root.current.querySelector("[data-first], button:enabled")?.focus();
    }, [menu, picking]);
    useEffect(() => {
        const outside = (e) => { if (!root.current?.contains(e.target))
            onClose(); };
        document.addEventListener("pointerdown", outside, true);
        window.addEventListener("resize", onClose);
        return () => {
            document.removeEventListener("pointerdown", outside, true);
            window.removeEventListener("resize", onClose);
        };
    }, [onClose]);
    const onKeyDown = (e) => {
        if (e.key === "Escape") {
            e.stopPropagation();
            if (picking)
                setPicking(null);
            else
                onClose();
            return;
        }
        const step = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
        if (!step)
            return;
        e.preventDefault();
        const buttons = [...root.current.querySelectorAll("button:enabled")];
        const index = buttons.indexOf(document.activeElement);
        buttons[(index + step + buttons.length) % buttons.length]?.focus();
    };
    const choose = (action) => { onClose(); action?.(); };
    let body;
    if (picking) {
        const units = UNITS.filter((u) => u.available && fits(picking.filter ?? "any", u));
        body = (_jsxs(_Fragment, { children: [_jsxs("button", { type: "button", onClick: () => setPicking(null), className: "flex h-8 w-full items-center gap-2 rounded-sm px-2 text-left text-sm font-medium hover:bg-surface-muted", children: [_jsx(ArrowLeft, { "aria-hidden": true, className: "size-4 text-muted" }), picking.label] }), _jsx("div", { className: "max-h-80 overflow-y-auto border-t border-border pt-1", children: CATEGORIES.map((category) => {
                        const own = units.filter((u) => u.category === category);
                        return own.length > 0 && (_jsxs("section", { children: [_jsx("h3", { className: "px-1 pt-1 text-[11px] font-medium text-muted", children: t(`flowsheet.categories.${category}`) }), _jsx("div", { className: "grid grid-cols-3 gap-0.5", children: own.map((u) => _jsx(Tile, { unit: u.type, label: t(`units.${u.type}`), onAdd: (type) => choose(() => picking.onPick(type)) }, u.type)) })] }, category));
                    }) })] }));
    }
    else {
        body = menu.items.map((item, i) => item === "separator"
            ? _jsx("div", { role: "separator", className: "my-1 border-t border-border" }, i)
            : (_jsxs("button", { type: "button", role: "menuitem", disabled: item.disabled, "aria-haspopup": item.onPick ? "menu" : undefined, onClick: () => (item.onPick ? setPicking(item) : choose(item.onSelect)), className: cn("flex h-7 w-full items-center gap-2 rounded-sm px-2 text-left text-sm focus:bg-accent-soft focus:outline-none disabled:opacity-45 enabled:hover:bg-accent-soft", item.danger && "text-error"), children: [_jsx(item.icon, { "aria-hidden": true, className: cn("size-4 shrink-0", !item.danger && "text-muted") }), _jsx("span", { className: "flex-1 truncate", children: item.label }), item.keys && _jsx("kbd", { className: "num pl-4 text-[11px] text-muted", children: item.keys }), item.onPick && _jsx(ChevronRight, { "aria-hidden": true, className: "size-3.5 text-muted" })] }, i)));
    }
    return createPortal(_jsxs("div", { ref: root, role: "menu", "aria-label": menu.title, tabIndex: -1, style: at, onKeyDown: onKeyDown, onContextMenu: (e) => e.preventDefault(), className: "nokey fixed z-50 w-64 rounded-md border border-border-strong bg-surface p-1 text-text shadow-[var(--opd-shadow)] outline-none", children: [!picking && _jsx("p", { className: "num truncate border-b border-border px-2 pb-1 text-xs font-medium text-muted", children: menu.title }), body] }), document.body);
}
