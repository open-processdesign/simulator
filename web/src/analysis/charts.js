import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
function niceTicks(min, max, count) {
    const raw = (max - min || 1) / count;
    const magnitude = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => s >= raw);
    const out = [];
    for (let v = Math.ceil(min / step - 1e-9) * step; v <= max + 1e-9 * step; v += step)
        out.push(Number(v.toPrecision(12)));
    return out;
}
const decimals = (ticks) => Math.max(0, ...ticks.map((v) => (String(Number(v.toPrecision(6))).split(".")[1] ?? "").length));
function Legend({ lines }) {
    return (_jsx("ul", { className: "flex flex-wrap gap-x-4 gap-y-0.5 text-xs text-muted", "aria-hidden": true, children: lines.map((l) => (_jsxs("li", { className: "flex items-center gap-1.5", children: [l.dots ? _jsx("svg", { width: 18, height: 8, children: _jsx("circle", { cx: 9, cy: 4, r: 3, fill: "var(--opd-surface)", stroke: l.color, strokeWidth: 1.75 }) })
                    : _jsx("svg", { width: 18, height: 4, children: _jsx("line", { x1: 0, x2: 18, y1: 2, y2: 2, stroke: l.color, strokeWidth: 2, strokeDasharray: l.dashed ? "4 3" : undefined }) }), l.name] }, l.id))) }));
}
/** Lines with their own x values on common axes; the pointer shows the nearest point of every line. */
export function XYChart({ title, xLabel, yLabel, lines, marks = [], xRange, yRange, square = false }) {
    const { i18n } = useTranslation();
    const lang = i18n.resolvedLanguage;
    const clip = useId();
    const [hover, setHover] = useState(null);
    const W = square ? 480 : 620, H = square ? 460 : 380, m = { l: 62, r: 16, t: 12, b: 44 };
    const all = lines.flatMap((l) => l.points);
    const span = (values) => {
        const lo = Math.min(...values), hi = Math.max(...values), pad = (hi - lo || Math.abs(hi) || 1) * 0.06;
        return [lo - pad, hi + pad];
    };
    const [x0, x1] = xRange ?? span(all.map((p) => p[0]));
    const [y0, y1] = yRange ?? span(all.map((p) => p[1]));
    const sx = (v) => m.l + ((v - x0) / (x1 - x0)) * (W - m.l - m.r);
    const sy = (v) => m.t + (1 - (v - y0) / (y1 - y0)) * (H - m.t - m.b);
    const xt = niceTicks(x0, x1, 5), yt = niceTicks(y0, y1, 5);
    const nearest = (l, x) => l.points.reduce((a, b) => (Math.abs(b[0] - x) < Math.abs(a[0] - x) ? b : a));
    const text = { fontSize: 11, fill: "var(--opd-text-muted)" };
    return (_jsxs("figure", { className: "relative m-0 flex flex-col gap-2", style: { maxWidth: W * 1.2 }, children: [_jsx(Legend, { lines: lines }), _jsxs("svg", { viewBox: `0 0 ${W} ${H}`, className: "w-full", role: "img", "aria-label": title, children: [_jsx("clipPath", { id: clip, children: _jsx("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b }) }), yt.map((v) => (_jsxs("g", { children: [_jsx("line", { x1: m.l, x2: W - m.r, y1: sy(v), y2: sy(v), stroke: "var(--opd-border)" }), _jsx("text", { x: m.l - 8, y: sy(v), dy: "0.32em", textAnchor: "end", fontFamily: "var(--opd-font-num)", ...text, children: formatNumber(v, lang, decimals(yt)) })] }, v))), xt.map((v) => (_jsxs("g", { children: [_jsx("line", { x1: sx(v), x2: sx(v), y1: H - m.b, y2: H - m.b + 4, stroke: "var(--opd-border-strong)" }), _jsx("text", { x: sx(v), y: H - m.b + 17, textAnchor: "middle", fontFamily: "var(--opd-font-num)", ...text, children: formatNumber(v, lang, decimals(xt)) })] }, v))), _jsx("line", { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b, stroke: "var(--opd-border-strong)" }), _jsx("text", { x: (m.l + W - m.r) / 2, y: H - 6, textAnchor: "middle", ...text, children: xLabel }), _jsx("text", { transform: `translate(12 ${(m.t + H - m.b) / 2}) rotate(-90)`, textAnchor: "middle", ...text, children: yLabel }), _jsx("g", { clipPath: `url(#${clip})`, children: lines.filter((l) => !l.dots).map((l) => (_jsx("polyline", { fill: "none", stroke: l.color, strokeWidth: 2, strokeLinejoin: "round", strokeDasharray: l.dashed ? "5 4" : undefined, points: l.points.map(([x, y]) => `${sx(x)},${sy(y)}`).join(" ") }, l.id))) }), lines.filter((l) => l.dots).flatMap((l) => l.points.map(([x, y], k) => (_jsx("circle", { cx: sx(x), cy: sy(y), r: 3.5, fill: "var(--opd-surface)", stroke: l.color, strokeWidth: 1.75 }, `${l.id}-${k}`)))), marks.map((p, k) => (_jsxs("g", { children: [_jsx("circle", { cx: sx(p.x), cy: sy(p.y), r: 4.5, fill: "var(--opd-surface)", stroke: "var(--opd-text)", strokeWidth: 1.5 }), _jsx("text", { x: sx(p.x), y: sy(p.y) + (sy(p.y) > H - m.b - 40 ? -26 : 20), textAnchor: p.x > (x0 + x1) / 2 ? "end" : "start", fontSize: 11, fill: "var(--opd-text)", stroke: "var(--opd-surface)", strokeWidth: 3, paintOrder: "stroke", children: p.label })] }, k))), hover !== null && _jsx("line", { x1: sx(hover), x2: sx(hover), y1: m.t, y2: H - m.b, stroke: "var(--opd-text-subtle)", pointerEvents: "none" }), _jsx("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent", onMouseLeave: () => setHover(null), onMouseMove: (e) => {
                            const box = e.currentTarget.getBoundingClientRect();
                            setHover(x0 + ((e.clientX - box.left) / box.width) * (x1 - x0));
                        } })] }), hover !== null && (_jsx("div", { role: "tooltip", className: "pointer-events-none absolute top-8 rounded-sm border border-border bg-surface px-2 py-1 text-xs shadow-[var(--opd-shadow)]", style: hover > (x0 + x1) / 2 ? { left: "13%" } : { right: "5%" }, children: lines.filter((l) => l.points.length > 2).map((l) => {
                    const [x, y] = nearest(l, hover);
                    return (_jsxs("div", { className: "flex items-center gap-1.5", children: [_jsx("span", { className: "inline-block size-2 rounded-full", style: { background: l.color } }), _jsx("span", { className: "text-muted", children: l.name }), _jsxs("span", { className: "num ml-auto pl-3 text-text", children: [formatNumber(x, lang, 3), " \u00B7 ", formatNumber(y, lang, 3)] })] }, l.id));
                }) }))] }));
}
/** Triangle with the first component at the top, the second at the lower left and the third at the lower right. */
export function TernaryChart({ title, names, region, paths, marks }) {
    const { i18n } = useTranslation();
    const S = 440, top = 44, left = 80, H = (S * Math.sqrt(3)) / 2;
    const at = (x) => [left + S * (x[2] + x[0] / 2), top + H * (1 - x[0])];
    const line = (points) => points.map((p) => at(p).map((v) => v.toFixed(1)).join(",")).join(" ");
    const corner = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
    const grid = [0.2, 0.4, 0.6, 0.8];
    const look = {
        curve: { stroke: "var(--opd-series-1)", strokeWidth: 1.4, opacity: 0.75 },
        boundary: { stroke: "var(--opd-text)", strokeWidth: 2.4 },
        tie: { stroke: "var(--opd-series-2)", strokeWidth: 1, opacity: 0.55 },
        binodal: { stroke: "var(--opd-series-2)", strokeWidth: 2.2 },
        stage: { stroke: "var(--opd-text)", strokeWidth: 1.3 },
    };
    // A small arrow in the middle of a curve points to the higher boiling temperature.
    const arrow = (points) => {
        const xy = points.map(at);
        const run = xy.map((p, k) => (k ? Math.hypot(p[0] - xy[k - 1][0], p[1] - xy[k - 1][1]) : 0));
        const total = run.reduce((a, b) => a + b, 0);
        let sum = 0, k = 1;
        while (k < xy.length - 1 && (sum += run[k]) < total / 2)
            k++;
        if (total < 30)
            return null;
        const angle = (Math.atan2(xy[k][1] - xy[k - 1][1], xy[k][0] - xy[k - 1][0]) * 180) / Math.PI;
        return _jsx("path", { d: "M-5,-3.5 L4,0 L-5,3.5 Z", transform: `translate(${xy[k][0]} ${xy[k][1]}) rotate(${angle})`, fill: "var(--opd-series-1)" });
    };
    return (_jsx("figure", { className: "m-0 max-w-2xl", children: _jsxs("svg", { viewBox: `0 0 ${S + 2 * left} ${H + top + 44}`, className: "w-full", role: "img", "aria-label": title, children: [region.map((points, k) => _jsx("polygon", { points: line(points), fill: "var(--opd-series-2)", opacity: 0.1 }, k)), grid.flatMap((g) => [[[g, 1 - g, 0], [g, 0, 1 - g]], [[1 - g, g, 0], [0, g, 1 - g]], [[1 - g, 0, g], [0, 1 - g, g]]]
                    .map((ends, k) => _jsx("polyline", { points: line(ends), stroke: "var(--opd-border)", fill: "none" }, `${g}-${k}`))), paths.map((p, k) => _jsx("polyline", { points: line(p.points), fill: "none", strokeLinejoin: "round", ...look[p.kind] }, k)), paths.map((p, k) => (p.kind === "curve" ? _jsx("g", { children: arrow(p.points) }, k) : null)), _jsx("polygon", { points: line(corner), fill: "none", stroke: "var(--opd-border-strong)", strokeWidth: 1.5 }), grid.map((g) => {
                    const [x, y] = at([g, 1 - g, 0]);
                    return _jsx("text", { x: x - 8, y: y, dy: "0.32em", textAnchor: "end", fontSize: 10, fill: "var(--opd-text-subtle)", fontFamily: "var(--opd-font-num)", children: formatNumber(g, i18n.resolvedLanguage, 1) }, g);
                }), names.map((n, k) => {
                    const [x, y] = at(corner[k]);
                    return _jsx("text", { x: x, y: k ? y + 34 : y - 26, textAnchor: "middle", fontSize: 13, fontWeight: 600, fill: "var(--opd-text)", children: n }, n);
                }), marks.map((p, k) => {
                    const [x, y] = at(p.x);
                    const right = p.x[2] >= p.x[1];
                    const vertex = p.x.findIndex((v) => v > 0.999);
                    const [dx, dy, anchor] = vertex === 0 ? [0, -12, "middle"] : vertex > 0 ? [0, 19, "middle"] : right ? [10, 4, "start"] : [-10, 4, "end"];
                    return (_jsxs("g", { children: [_jsx("circle", { cx: x, cy: y, r: 5, strokeWidth: 1.8, stroke: "var(--opd-text)", fill: p.kind === "stable_node" ? "var(--opd-text)" : p.kind === "unstable_node" ? "var(--opd-accent)" : "var(--opd-surface)" }), _jsx("text", { x: x + dx, y: y + dy, textAnchor: anchor, fontSize: 11, fontFamily: "var(--opd-font-num)", fill: "var(--opd-text)", stroke: "var(--opd-surface)", strokeWidth: 3, paintOrder: "stroke", children: p.label })] }, k));
                })] }) }));
}
