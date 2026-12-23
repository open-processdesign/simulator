import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
export const SYMBOL_SIZE = 64;
export const COLUMN_HEIGHT = 112;
const CONTACT_HEIGHT = 96;
export const FAMILIES = ["column", "vessel", "reactor", "heat", "rotating", "mixing", "feed", "product"];
/** Thin line in another colour, for arrows on small parts. */
const slim = (p) => ({ strokeWidth: p.thin.strokeWidth });
// ---- shared shapes ---------------------------------------------------------------------------
/** Upright vessel with dished heads and weld seams. */
function up(p, family, x1, x2, y1, y2, head) {
    const r = (x2 - x1) / 2;
    return (_jsxs(_Fragment, { children: [_jsx("path", { d: `M${x1} ${y1 + head} A${r} ${head} 0 0 1 ${x2} ${y1 + head} V${y2 - head} A${r} ${head} 0 0 1 ${x1} ${y2 - head} Z`, fill: p.paint(family) }), _jsx("path", { d: `M${x1} ${y1 + head} H${x2} M${x1} ${y2 - head} H${x2}`, ...p.thin })] }));
}
/** Lying drum with dished heads and weld seams. */
function lie(p, family, x1, x2, y1, y2, head) {
    const r = (y2 - y1) / 2;
    return (_jsxs(_Fragment, { children: [_jsx("path", { d: `M${x1 + head} ${y1} H${x2 - head} A${head} ${r} 0 0 1 ${x2 - head} ${y2} H${x1 + head} A${head} ${r} 0 0 1 ${x1 + head} ${y1} Z`, fill: p.paint(family, "flat") }), _jsx("path", { d: `M${x1 + head} ${y1} V${y2} M${x2 - head} ${y1} V${y2}`, ...p.thin })] }));
}
/** Two legs under an upright vessel, drawn before it. */
const legs = (p, x1, x2, y1, y2 = 62) => (_jsx("path", { d: `M${x1} ${y1} V${y2} M${x2} ${y1} V${y2} M${x1 - 3} ${y2} H${x1 + 3} M${x2 - 3} ${y2} H${x2 + 3}`, ...p.bold }));
/** Two saddles under a lying vessel, drawn before it. */
const saddles = (p, x1, x2, y1, y2, family = "mixing") => (_jsx("path", { d: `M${x1 - 3} ${y1} H${x1 + 3} L${x1 + 5} ${y2} H${x1 - 5} Z M${x2 - 3} ${y1} H${x2 + 3} L${x2 + 5} ${y2} H${x2 - 5} Z`, fill: p.paint(family, "flat") }));
const dots = (points, r = 1.5) => points.map(([x, y]) => _jsx("circle", { cx: x, cy: y, r: r, fill: "currentColor", stroke: "none" }, `${x}-${y}`));
const cross = (x1, x2, y1, y2) => `M${x1} ${y1} L${x2} ${y2} M${x2} ${y1} L${x1} ${y2}`;
const rows = (x1, x2, ys) => ys.map((y) => `M${x1} ${y} H${x2}`).join(" ");
const posts = (y1, y2, xs) => xs.map((x) => `M${x} ${y1} V${y2}`).join(" ");
/** Trays that leave a downcomer on alternating sides. */
const trays = (x1, x2, ys, gap = 5) => ys.map((y, i) => (i % 2 ? `M${x1 + gap} ${y} H${x2} M${x1 + gap} ${y} V${y + 4}` : `M${x1} ${y} H${x2 - gap} M${x2 - gap} ${y} V${y + 4}`)).join(" ");
/** Slanted sheets of a structured packing block. */
const sheets = (x1, x2, y1, y2, step = 5) => {
    const out = [];
    const w = x2 - x1, h = y2 - y1;
    for (let s = -h + step; s < w; s += step) {
        const a = Math.max(0, s), b = Math.min(w, s + h);
        out.push(`M${x1 + a} ${y2 - (a - s)} L${x1 + b} ${y2 - (b - s)}`);
    }
    return `${out.join(" ")} M${x1} ${y1} H${x2} M${x1} ${y2} H${x2}`;
};
/** Outline of a gear wheel with eight teeth between radius r and R. */
const gear = (x, y, r, R, turn) => `M${Array.from({ length: 32 }, (_, i) => {
    const a = turn + ((i - 0.5) * Math.PI) / 16;
    const radius = i % 4 < 2 ? R : r;
    return `${(x + radius * Math.cos(a)).toFixed(1)} ${(y + radius * Math.sin(a)).toFixed(1)}`;
}).join(" L")} Z`;
/** Agitator: motor on the head, shaft and impeller. */
const agitator = (p, x, top, y, r = 9) => (_jsxs(_Fragment, { children: [_jsx("path", { d: `M${x} ${top} V${y}`, ...p.bold }), _jsx("path", { d: `M${x - r} ${y - 3.5} L${x} ${y} L${x + r} ${y - 3.5} V${y + 3.5} L${x} ${y} L${x - r} ${y + 3.5} Z`, fill: p.paint("mixing", "flat") })] }));
const motor = (p, x, y) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: x - 6, y: y, width: 12, height: 8, rx: 1, fill: p.paint("mixing", "flat") }), _jsx("path", { d: posts(y + 2, y + 6, [x - 2.5, x, x + 2.5]), ...p.thin })] }));
// ---- feeds, products and tanks ----------------------------------------------------------------
/** Storage tanks: a feed or a product can be drawn as the tank it comes from or goes to. */
const tanks = (family, port) => {
    const ports = (depth) => (port === "out" ? { out: ["right", 64 - depth, 32] } : { in: ["left", depth, 32] });
    return {
        cone_tank: {
            ports: ports(11),
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "11", y: "21", width: "42", height: "37", fill: p.paint(family) }), _jsx("polygon", { points: "8,21 32,7 56,21", fill: p.paint(family, "flat") }), _jsx("path", { d: rows(11, 53, [33, 45]), ...p.thin }), _jsx("path", { d: "M6 58 H58", ...p.bold })] })),
        },
        floating_roof_tank: {
            ports: ports(11),
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "11", y: "10", width: "42", height: "48", fill: p.paint(family) }), _jsx("path", { d: "M12 27 H52 V57 H12 Z", ...p.liquid }), _jsx("path", { d: "M8 10 H56 M8 15 H56", ...p.thin }), _jsx("rect", { x: "13", y: "22", width: "38", height: "5", fill: p.paint("mixing", "flat") }), _jsx("path", { d: "M20 22 V12 M44 22 V12 M6 58 H58", ...p.bold })] })),
        },
        sphere: {
            ports: ports(11),
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M17 40 L13 61 M47 40 L51 61 M32 48 V61 M15 51 L32 61 L49 51 M9 61 H55", ...p.bold }), _jsx("circle", { cx: "32", cy: "29", r: "21", fill: p.paint(family, "ball") }), _jsx("path", { d: "M11 29 A21 6 0 0 0 53 29 M32 8 A9 21 0 0 0 32 50", ...p.thin })] })),
        },
        bullet: {
            ports: ports(4),
            body: (p) => (_jsxs(_Fragment, { children: [saddles(p, 18, 46, 44, 56), lie(p, family, 4, 60, 18, 46, 8), _jsx("path", { d: "M29 18 V13 H35 V18", fill: p.paint(family) })] })),
        },
        gas_cylinders: {
            ports: ports(9),
            body: (p) => (_jsxs(_Fragment, { children: [[9, 25, 41].map((x) => (_jsxs("g", { children: [_jsx("path", { d: `M${x + 5} 14 V8 H${x + 9} V14`, fill: p.paint("mixing") }), _jsx("path", { d: `M${x} 22 C${x} 14 ${x + 14} 14 ${x + 14} 22 V59 H${x} Z`, fill: p.paint(family) })] }, x))), _jsx("path", { d: "M9 40 H55 M9 45 H55", ...p.thin })] })),
        },
    };
};
// ---- mixing -------------------------------------------------------------------------------------
const MIXER_PORTS = { in1: ["left", 12, 16], in2: ["left", 12, 32], in3: ["left", 12, 48], out: ["right", 52, 32] };
const SPLITTER_PORTS = { in: ["left", 12, 32], out1: ["right", 52, 16], out2: ["right", 52, 32], out3: ["right", 52, 48] };
// ---- separators ---------------------------------------------------------------------------------
const FLASH_PORTS = { in: ["left", 17, 28], vapor: ["top", 32, 4], liquid: ["bottom", 32, 57] };
/** Component splitter: feed at mid-height, products above and below. */
const SEPARATOR_PORTS = (left, top, bottom) => ({ in: ["left", left, 32], top: ["top", 32, top], bottom: ["bottom", 32, bottom] });
const DRUM_PORTS = { in: ["left", 6, 31], light_liquid: ["right", 58, 31], heavy_liquid: ["bottom", 32, 55] };
const drumPorts = (depth, three, x1 = 6, top = 16) => ({
    in: ["left", x1, 31], ...(three ? { vapor: ["top", 32, top] } : {}),
    light_liquid: ["right", 64 - x1, 31], heavy_liquid: ["bottom", 32, depth],
});
/** Liquid–liquid drums, with a vapour space when `three`. */
const settlers = (three) => {
    const surface = three ? 24 : 18;
    return {
        boot: {
            ports: drumPorts(DRUM_PORTS.heavy_liquid[2], three),
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M25 42 H39 V50 A7 5 0 0 1 25 50 Z", fill: p.paint("vessel") }), lie(p, "vessel", 6, 58, 16, 46, 7), three && _jsx("path", { d: rows(13, 51, [surface]), ...p.thin, strokeDasharray: "4 2.5" }), _jsx("path", { d: "M26 37 H38 V50 A6 4 0 0 1 26 50 Z", ...p.liquid }), _jsx("path", { d: "M7.5 37 H56.5", ...p.bold })] })),
        },
        weir: {
            ports: drumPorts(47, three),
            body: (p) => (_jsxs(_Fragment, { children: [saddles(p, 16, 48, 45, 58), lie(p, "vessel", 6, 58, 15, 47, 7), _jsx("path", { d: "M8 37 H40 V46 H13 Q9 43 8 37 Z", ...p.liquid }), _jsx("path", { d: `M41 47 V${surface + 3}`, ...p.bold, strokeWidth: 3 }), _jsx("path", { d: `M8 ${surface + 3} H41 M7.5 37 H41 M41 34 H57`, ...p.thin })] })),
        },
        plate_pack: {
            ports: drumPorts(47, three),
            body: (p) => (_jsxs(_Fragment, { children: [saddles(p, 16, 48, 45, 58), lie(p, "vessel", 6, 58, 15, 47, 7), _jsx("path", { d: "M20 42 L26 20 M25 42 L31 20 M30 42 L36 20 M35 42 L41 20 M40 42 L46 20", ...p.bold }), three && _jsx("path", { d: "M6.5 25 H20", ...p.thin, strokeDasharray: "4 2.5" })] })),
        },
        vertical: {
            ports: drumPorts(58, three, 17, 4),
            body: (p) => (_jsxs(_Fragment, { children: [legs(p, 21, 43, 50), up(p, "vessel", 17, 47, 4, 58, 8), _jsx("path", { d: "M18 40 H46 V50 A14 7 0 0 1 18 50 Z", ...p.liquid }), _jsx("path", { d: "M17 40 H47", ...p.bold }), _jsx("path", { d: three ? "M17 24 H47 M24 31 H40 M24 31 V35 M40 31 V35" : "M24 27 H40 M24 27 V31 M40 27 V31", ...p.thin })] })),
        },
    };
};
// ---- contact columns ----------------------------------------------------------------------------
const CONTACT_PORTS = { liquid_in: ["left", 20, 18], gas_in: ["left", 20, 78], vapor: ["top", 32, 4], liquid: ["bottom", 32, 90] };
/** Shell x 20–44, y 4–90, on a skirt. */
const contactShell = (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M22 84 L19 95 H45 L42 84 Z", fill: p.paint("mixing") }), up(p, "column", 20, 44, 4, 90, 7)] }));
/** Which way the solute goes: into the liquid (absorber) or out of it (stripper). */
const transfer = (p, into) => (into
    ? _jsx("path", { d: "M32 43 V53 M28 49 L32 53 L36 49", ...p.cold })
    : _jsx("path", { d: "M32 53 V43 M28 47 L32 43 L36 47", ...p.hot }));
const contactColumns = (into) => {
    const draw = (inner) => ({
        ports: CONTACT_PORTS, height: CONTACT_HEIGHT, body: (p) => _jsxs(_Fragment, { children: [contactShell(p), inner(p), transfer(p, into)] }),
    });
    return {
        packed: draw((p) => _jsx("path", { d: `${rows(20, 44, [23, 40, 56, 73])} ${cross(20, 44, 23, 40)} ${cross(20, 44, 56, 73)}`, ...p.thin })),
        trays: draw((p) => _jsx("path", { d: trays(20, 44, [22, 29, 36, 58, 65, 72]), ...p.thin })),
        structured: draw((p) => _jsx("path", { d: `${sheets(20, 44, 22, 40)} ${sheets(20, 44, 56, 74)}`, ...p.thin })),
        spray: draw((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M20 18 H38 M26 18 V21 M32 18 V21 M38 18 V21", ...p.bold }), _jsx("path", { d: "M26 24 L23 38 M26 24 L29 38 M38 24 L35 38 M38 24 L41 38 M32 24 V38", ...p.thin, strokeDasharray: "2.5 2.5" }), dots([[25, 60], [32, 63], [39, 60], [28, 68], [36, 69]])] }))),
    };
};
const EXTRACTOR_PORTS = { heavy_liquid_in: ["left", 20, 18], light_liquid_in: ["left", 20, 78],
    light_liquid: ["top", 32, 4], heavy_liquid: ["bottom", 32, 90] };
const extractor = (inner) => ({
    ports: EXTRACTOR_PORTS, height: CONTACT_HEIGHT, body: (p) => _jsxs(_Fragment, { children: [contactShell(p), inner(p)] }),
});
// ---- distillation -------------------------------------------------------------------------------
/** Shell x 12–34, y 8–100, with condenser, reflux drum and reboiler: every solved column has them. */
const COLUMN_PORTS = { in: ["left", 12, 56], distillate: ["right", 60, 30], bottoms: ["right", 54, 95] };
/** The rigorous column also takes two extra feeds (T115B) and two side draws (T115C). */
const RIGOROUS_PORTS = {
    ...COLUMN_PORTS, in2: ["left", 12, 38], in3: ["left", 12, 74],
    liquid_side_draw: ["right", 34, 70], vapor_side_draw: ["right", 34, 48],
};
const INTERNALS = {
    trays: (p) => _jsx("path", { d: trays(12, 34, [21, 28, 35, 42, 49, 56, 63, 70, 77, 84]), ...p.thin }),
    packed: (p) => _jsx("path", { d: `${rows(12, 34, [20, 48, 60, 88])} ${cross(12, 34, 20, 48)} ${cross(12, 34, 60, 88)}`, ...p.thin }),
    structured: (p) => _jsx("path", { d: `${sheets(12, 34, 20, 48)} ${sheets(12, 34, 60, 88)}`, ...p.thin }),
    // The shortcut method knows no stages one by one: a dashed centre line instead.
    shortcut: (p) => _jsx("path", { d: "M23 18 V90", ...p.bold, strokeDasharray: "6 4" }),
};
const column = (internals, ports, partial = false, thermosiphon = false) => ({
    ports, height: COLUMN_HEIGHT,
    body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M23 8 V3 H48 V6 M48 20 V25 M40 30 H34", ...p.bold }), _jsx("path", { d: "M14 95 L11 109 H35 L32 95 Z", fill: p.paint("mixing") }), up(p, "column", 12, 34, 8, 100, 6), INTERNALS[internals](p), _jsx("circle", { cx: "48", cy: "13", r: "7", fill: p.paint("heat", "ball") }), _jsx("path", { d: "M57 4 L39.5 21.5 M39.5 15 V21.5 H46", ...p.cold, ...slim(p) }), lie(p, "vessel", 39, 60, 25, 35, 3), partial && _jsx("path", { "data-part": "vapour-outlet", d: "M53 25 V21 H62 V30", ...p.bold }), thermosiphon ? (_jsxs("g", { "data-part": "thermosiphon", children: [_jsx("path", { d: "M23 100 V108 H47 V105 M47 86 V80 H34 M34 92 H38 V95 H54", ...p.bold }), _jsx("rect", { x: "42", y: "85", width: "10", height: "21", rx: "2", fill: p.paint("heat") }), _jsx("path", { d: "M47 102 V89 M43.8 92.5 L47 89 L50.2 92.5", ...p.hot })] })) : (_jsxs(_Fragment, { children: [_jsx("path", { d: "M23 100 V108 H47 V103 M47 87 V82 H34", ...p.bold }), _jsx("circle", { cx: "47", cy: "95", r: "8", fill: p.paint("heat", "ball") }), _jsx("path", { d: "M38.5 103.5 L56 86 M49.5 86 H56 V92.5", ...p.hot, ...slim(p) })] }))] })),
});
/** The internals the user picks, combined with the condenser and reboiler of the calculation. */
const columnFamily = (internals) => Object.fromEntries([[false, false, ""], [true, false, "_partial"], [false, true, "_thermosiphon"], [true, true, "_partial_thermosiphon"]]
    .map(([partial, thermosiphon, suffix]) => [`${internals}${suffix}`, column(internals, RIGOROUS_PORTS, partial, thermosiphon)]));
// ---- heat ---------------------------------------------------------------------------------------
const DUTY_PORTS = { in: ["left", 13, 32], out: ["right", 51, 32] };
const dutyArrow = (p, cooling) => (cooling
    ? _jsx("path", { "data-part": "heat-out", d: "M52 10 L12 52 M12 44 V52 H20", ...p.cold })
    : _jsx("path", { "data-part": "heat-in", d: "M12 54 L52 12 M44 12 H52 V20", ...p.hot }));
const roundExchanger = (cooling) => ({
    ports: DUTY_PORTS,
    body: (p) => (_jsxs(_Fragment, { children: [_jsx("circle", { cx: "32", cy: "32", r: "19", fill: p.paint("heat", "ball") }), _jsx("path", { d: "M13 32 H21 L26 24 L32 40 L38 24 L43 32 H51", ...p.thin }), dutyArrow(p, cooling)] })),
});
const tubularExchanger = (cooling) => ({
    ports: { in: ["left", 5, 32], out: ["right", 59, 32] },
    body: (p) => (_jsxs(_Fragment, { children: [lie(p, "heat", 5, 59, 20, 44, 7), _jsx("path", { d: rows(12, 52, [26, 32, 38]), ...p.thin }), _jsx("path", { d: "M12 17 V47 M52 17 V47", ...p.bold, strokeWidth: 3 }), cooling
                ? _jsx("path", { "data-part": "heat-out", d: "M32 14 V54 M27 49 L32 54 L37 49", ...p.cold })
                : _jsx("path", { "data-part": "heat-in", d: "M32 54 V10 M27 15 L32 10 L37 15", ...p.hot })] })),
});
const HX_PORTS = { hot_in: ["top", 21, 19], cold_in: ["left", 5, 32], hot_out: ["bottom", 43, 45], cold_out: ["right", 59, 32] };
/** Same port positions on the box, with the nozzle depths of one subtype. */
const hxPorts = (left, top, bottom) => ({
    hot_in: ["top", 21, top], cold_in: ["left", left, 32], hot_out: ["bottom", 43, bottom], cold_out: ["right", 64 - left, 32],
});
// ---- pressure -----------------------------------------------------------------------------------
const VALVE_PORTS = { in: ["left", 9, 36], out: ["right", 55, 36] };
const bowtie = (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M9 23 L32 36 L9 49 Z M55 23 L32 36 L55 49 Z", fill: p.paint("rotating", "flat") }), _jsx("path", { d: "M9 21 V51 M55 21 V51", ...p.bold })] }));
const valve = (body) => ({ ports: VALVE_PORTS, body });
const pumpBase = (p) => _jsx("path", { d: "M18 50 L10 60 H50 L42 50 Z", fill: p.paint("mixing", "flat") });
const pump = (body, inlet = 11, outlet = 57) => ({ ports: { in: ["left", inlet, 36], out: ["right", outlet, 18] }, body });
const ROTATING_PORTS = { in: ["left", 13, 32], out: ["right", 51, 32] };
const shaft = (p, y = 32) => _jsx("path", { d: `M5 ${y} H59`, ...p.bold, strokeWidth: 3 });
/** Casing that narrows with the gas volume. */
const casing = (inner) => ({
    ports: ROTATING_PORTS,
    body: (p) => _jsxs(_Fragment, { children: [shaft(p), _jsx("polygon", { points: "13,9 51,21 51,43 13,55", fill: p.paint("rotating", "flat") }), inner?.(p)] }),
});
const screwCompressor = {
    ports: { in: ["left", 8, 32], out: ["right", 56, 32] },
    body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "8", y: "15", width: "48", height: "34", rx: "4", fill: p.paint("rotating", "flat") }), _jsx("path", { d: "M8 32 H56 M13 32 L19 15 M23 32 L29 15 M33 32 L39 15 M43 32 L49 15 M13 32 L19 49 M23 32 L29 49 M33 32 L39 49 M43 32 L49 49", ...p.thin })] })),
};
const reciprocating = {
    ports: { in: ["left", 6, 32], out: ["right", 58, 32] },
    body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "28", y: "19", width: "30", height: "26", fill: p.paint("rotating", "flat") }), _jsx("rect", { x: "37", y: "19", width: "6", height: "26", fill: p.paint("mixing") }), _jsx("circle", { cx: "17", cy: "32", r: "11", fill: p.paint("mixing", "ball") }), _jsx("path", { d: "M17 32 L22 25 L37 32", ...p.bold }), dots([[17, 32], [22, 25]], 2), _jsx("path", { d: posts(16, 48, [30.5, 55.5]), ...p.thin })] })),
};
const expanderPorts = ROTATING_PORTS;
const turbine = (inner) => ({
    ports: expanderPorts,
    body: (p) => _jsxs(_Fragment, { children: [shaft(p), _jsx("polygon", { points: "13,21 51,9 51,55 13,43", fill: p.paint("rotating", "flat") }), inner?.(p)] }),
});
// ---- reactors -----------------------------------------------------------------------------------
const REACTOR_PORTS = { in: ["left", 15, 18], out: ["right", 49, 46] };
/** Upright reactor x 15–49, y 4–57, on legs. */
const reactor = (inner) => ({
    ports: REACTOR_PORTS,
    body: (p) => _jsxs(_Fragment, { children: [legs(p, 20, 44, 48), up(p, "reactor", 15, 49, 4, 57, 8), inner(p)] }),
});
const jacket = (p, x1, x2, y1, y2) => (_jsx("path", { d: `M${x1} ${y1} H${x2} V${y2 - 9} Q${x2} ${y2} ${(x1 + x2) / 2} ${y2} Q${x1} ${y2} ${x1} ${y2 - 9} Z`, fill: p.paint("heat") }));
const equilibriumMark = (p) => _jsx("path", { d: "M22 28 H42 L36 22.5 M42 35 H22 L28 40.5", ...p.bold });
const gibbsMark = (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M22 21 C26 47 38 47 42 21", ...p.bold }), dots([[32, 40.4]], 2.8)] }));
/** Bars of different length: product yields. */
const yieldMark = (p) => _jsx("path", { d: "M22 21 V44 M22 26 H42 M22 33 H33 M22 40 H38", ...p.bold });
/** Equilibrium-type reactors differ by what they are built like; the mark says how they are solved. */
const markedReactors = (mark) => ({
    vessel: reactor(mark),
    fixed_bed: reactor((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: `${sheets(15, 49, 12, 19)} ${sheets(15, 49, 44, 50)}`, ...p.thin }), mark(p)] }))),
    jacketed: {
        ports: { in: ["left", 15, 18], out: ["right", 53, 46] },
        body: (p) => _jsxs(_Fragment, { children: [legs(p, 18, 46, 50), jacket(p, 11, 53, 24, 61), up(p, "reactor", 15, 49, 4, 57, 8), mark(p)] }),
    },
});
const CSTR_PORTS = { in: ["left", 13, 21], out: ["right", 51, 48] };
const PFR_PORTS = { in: ["left", 4, 32], out: ["right", 60, 32] };
const tube = (inner) => ({ ports: PFR_PORTS, body: (p) => _jsxs(_Fragment, { children: [lie(p, "reactor", 4, 60, 20, 44, 6), inner(p)] }) });
// ---- the table ----------------------------------------------------------------------------------
/** Every unit type with its subtypes. The first subtype is the one a new unit gets. */
export const EQUIPMENT = {
    feed: {
        arrow: {
            ports: { out: ["right", 58, 32] },
            body: (p) => _jsx("polygon", { points: "5,23 34,23 34,13 58,32 34,51 34,41 5,41", fill: p.paint("feed", "flat") }),
        },
        ...tanks("feed", "out"),
    },
    product: {
        arrow: {
            ports: { in: ["left", 6, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("polygon", { points: "6,23 35,23 35,13 59,32 35,51 35,41 6,41", fill: p.paint("product", "flat") }), _jsx("path", { d: "M12 23 V41", ...p.bold })] })),
        },
        ...tanks("product", "in"),
    },
    mixer: {
        triangle: {
            ports: MIXER_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("polygon", { points: "12,7 52,32 12,57", fill: p.paint("mixing", "flat") }), _jsx("path", { d: "M16 19 L36 32 L16 45 M16 32 H36", ...p.thin })] })),
        },
        static: {
            ports: { in1: ["left", 6, 16], in2: ["left", 6, 32], in3: ["left", 6, 48], out: ["right", 58, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "18", y: "22", width: "40", height: "20", fill: p.paint("mixing", "flat") }), _jsx("path", { d: "M22 42 C28 42 28 22 34 22 C40 22 40 42 46 42 C52 42 52 22 58 22 M22 22 C28 22 28 42 34 42 C40 42 40 22 46 22 C52 22 52 42 58 42", ...p.thin }), _jsx("rect", { x: "6", y: "8", width: "12", height: "48", rx: "3", fill: p.paint("mixing") })] })),
        },
        stirred: {
            ports: MIXER_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M12 12 V50 Q12 58 32 58 Q52 58 52 50 V12 Z", fill: p.paint("mixing") }), _jsx("path", { d: "M13 22 H51 V50 Q51 57 32 57 Q13 57 13 50 Z", ...p.liquid }), motor(p, 32, 2), agitator(p, 32, 10, 42, 11)] })),
        },
        box: {
            ports: MIXER_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "12", y: "9", width: "40", height: "46", rx: "2", fill: p.paint("mixing", "flat") }), _jsx("path", { d: "M16 16 L34 32 L16 48 M16 32 H46 M40 26 L46 32 L40 38", ...p.bold })] })),
        },
    },
    splitter: {
        triangle: {
            ports: SPLITTER_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("polygon", { points: "12,32 52,7 52,57", fill: p.paint("mixing", "flat") }), _jsx("path", { d: "M48 19 L28 32 L48 45 M28 32 H48", ...p.thin })] })),
        },
        manifold: {
            ports: { in: ["left", 6, 32], out1: ["right", 58, 16], out2: ["right", 58, 32], out3: ["right", 58, 48] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "6", y: "26", width: "22", height: "12", fill: p.paint("mixing", "flat") }), [16, 32, 48].map((y) => _jsx("rect", { x: "38", y: y - 4, width: "20", height: "8", fill: p.paint("mixing", "flat") }, y)), _jsx("rect", { x: "26", y: "7", width: "13", height: "50", rx: "3", fill: p.paint("mixing") })] })),
        },
        box: {
            ports: SPLITTER_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "12", y: "9", width: "40", height: "46", rx: "2", fill: p.paint("mixing", "flat") }), _jsx("path", { d: "M17 32 H47 M28 32 L46 17 M28 32 L46 47 M39 17 H46 V24 M39 47 H46 V40", ...p.bold })] })),
        },
    },
    component_splitter: {
        block: {
            ports: SEPARATOR_PORTS(8, 10, 54),
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "8", y: "10", width: "48", height: "44", rx: "3", fill: p.paint("vessel", "flat") }), _jsx("path", { d: "M8 32 H24 M24 32 L42 18 M24 32 L42 46 M35 17.5 H42.5 V25 M35 46.5 H42.5 V39", ...p.bold })] })),
        },
        membrane: {
            ports: SEPARATOR_PORTS(4, 18, 46),
            body: (p) => (_jsxs(_Fragment, { children: [lie(p, "vessel", 4, 60, 18, 46, 7), _jsx("path", { d: "M11 42 L53 22", ...p.bold, strokeDasharray: "4 3" })] })),
        },
        adsorber: {
            ports: SEPARATOR_PORTS(17, 4, 57),
            body: (p) => (_jsxs(_Fragment, { children: [legs(p, 22, 42, 48), up(p, "vessel", 17, 47, 4, 57, 8), _jsx("path", { d: "M17 20 H47 M17 26 H47 M17 45 H47", ...p.bold, strokeWidth: p.thin.strokeWidth }), dots([[21, 30], [27, 30], [33, 30], [39, 30], [44, 30], [24, 35], [30, 35], [36, 35], [42, 35], [21, 40], [27, 40], [33, 40], [39, 40], [44, 40]], 1.6)] })),
        },
    },
    flash: {
        vertical: {
            ports: FLASH_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [legs(p, 22, 42, 48), up(p, "vessel", 17, 47, 4, 57, 8), _jsx("path", { d: "M18 39 H46 V49 A14 7 0 0 1 18 49 Z", ...p.liquid }), _jsx("path", { d: "M17 39 H47", ...p.bold })] })),
        },
        demister: {
            ports: FLASH_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [legs(p, 22, 42, 48), up(p, "vessel", 17, 47, 4, 57, 8), _jsx("path", { d: `${rows(17, 47, [15, 22])} M17 22 L22 15 M22 22 L27 15 M27 22 L32 15 M32 22 L37 15 M37 22 L42 15 M42 22 L47 15`, ...p.thin }), _jsx("path", { d: "M18 41 H46 V49 A14 7 0 0 1 18 49 Z", ...p.liquid }), _jsx("path", { d: "M17 28 H27 V33 M17 41 H47", ...p.bold })] })),
        },
        horizontal: {
            ports: { in: ["left", 5, 28], vapor: ["top", 32, 15], liquid: ["bottom", 32, 47] },
            body: (p) => (_jsxs(_Fragment, { children: [saddles(p, 16, 48, 45, 58), lie(p, "vessel", 5, 59, 15, 47, 8), _jsx("path", { d: "M6 34 H58 Q57 44 51 46 H13 Q7 44 6 34 Z", ...p.liquid }), _jsx("path", { d: "M5.5 34 H58.5", ...p.bold })] })),
        },
        cyclone: {
            ports: { in: ["left", 15, 28], vapor: ["top", 32, 4], liquid: ["bottom", 32, 60] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M15 14 H49 V33 L36 60 H28 L15 33 Z", fill: p.paint("vessel") }), _jsx("path", { d: "M27 14 V4 H37 V14", fill: p.paint("vessel") }), _jsx("path", { d: "M27 14 V27 H37 V14 M15 33 H49", ...p.thin }), _jsx("path", { d: "M19 35 Q32 43 44 36 M23 43 Q32 49 41 44 M27 51 Q32 54 37 51", ...p.bold })] })),
        },
    },
    decanter: settlers(false),
    three_phase_flash: settlers(true),
    absorber: contactColumns(true),
    stripper: (({ trays: first, ...rest }) => ({ trays: first, ...rest }))(contactColumns(false)),
    liquid_liquid_extractor: {
        sieve_plates: extractor((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: trays(20, 44, [24, 35, 46, 57, 68], 6), ...p.thin }), dots([[25, 29.5], [32, 29.5], [32, 40.5], [39, 40.5], [25, 51.5], [32, 51.5], [32, 62.5], [39, 62.5], [25, 74], [32, 74]])] }))),
        rotating_discs: extractor((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M32 13 V81", ...p.bold }), _jsx("path", { d: [29, 41, 53, 65].map((y) => `M25 ${y} H39`).join(" "), ...p.bold, strokeWidth: 3.4 }), _jsx("path", { d: [23, 35, 47, 59, 71].map((y) => `M20 ${y} H25 M39 ${y} H44`).join(" "), ...p.thin })] }))),
        packed: extractor((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: `${rows(20, 44, [24, 70])} ${cross(20, 44, 24, 47)} ${cross(20, 44, 47, 70)}`, ...p.thin }), dots([[32, 28], [25, 47], [39, 47], [32, 66]])] }))),
    },
    heater: {
        round: roundExchanger(false),
        round_cooling: roundExchanger(true),
        shell_tube: tubularExchanger(false),
        shell_tube_cooling: tubularExchanger(true),
        fired: {
            ports: { in: ["left", 10, 32], out: ["right", 54, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M27 14 V2 H37 V14", fill: p.paint("mixing") }), _jsx("path", { d: "M10 58 V27 L25 14 H39 L54 27 V58 Z", fill: p.paint("heat") }), _jsx("path", { d: "M10 32 H46 V37 H18 V42 H54 V32", ...p.bold }), _jsx("path", { "data-part": "heat-in", d: "M18 56 Q16 51 20 47 Q24 51 22 56 M30 56 Q28 51 32 47 Q36 51 34 56 M42 56 Q40 51 44 47 Q48 51 46 56", ...p.hot }), _jsx("path", { d: "M7 58 H57", ...p.bold })] })),
        },
        electric: {
            ports: { in: ["left", 8, 32], out: ["right", 56, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "8", y: "18", width: "48", height: "28", rx: "2", fill: p.paint("heat", "flat") }), _jsx("path", { d: "M12 32 H17 L20 24 L26 40 L32 24 L38 40 L44 24 L47 32 H52", ...p.bold }), _jsx("path", { "data-part": "heat-in", d: "M34 3 L28 10 H35 L30 16", ...p.hot }), _jsx("path", { d: "M20 46 V54 M44 46 V54 M15 54 H49", ...p.bold })] })),
        },
        air_cooler: {
            ports: { in: ["left", 5, 32], out: ["right", 59, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M12 38 V61 M52 38 V61", ...p.bold }), _jsx("rect", { x: "5", y: "22", width: "54", height: "17", fill: p.paint("heat", "flat") }), _jsx("path", { d: posts(22, 39, [11, 16, 21, 26, 38, 43, 48, 53]), ...p.thin }), _jsx("path", { "data-part": "heat-out", d: "M32 38 V9 M26.5 15 L32 9 L37.5 15", ...p.cold }), _jsx("path", { d: "M32 50 Q24 43 17 49 Q24 55 32 50 Q40 57 47 51 Q40 45 32 50 Z", fill: p.paint("mixing", "flat") })] })),
        },
    },
    heat_exchanger: {
        fixed_tubes: {
            // Shell side (hot) top to bottom, tube side (cold) left to right.
            ports: HX_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [lie(p, "heat", 5, 59, 19, 45, 8), _jsx("path", { d: rows(13, 51, [26, 32, 38]), ...p.thin }), _jsx("path", { d: "M24 19 V36 M32 45 V28 M40 19 V36", ...p.thin }), _jsx("path", { d: "M13 15 V49 M51 15 V49", ...p.bold, strokeWidth: 3.2 })] })),
        },
        u_tubes: {
            ports: HX_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [lie(p, "heat", 5, 59, 19, 45, 8), _jsx("path", { d: "M13 24 H43 A8 8 0 0 1 43 40 H13 M13 29 H43 A3 3 0 0 1 43 35 H13", ...p.bold }), _jsx("path", { d: "M5 32 H13", ...p.thin }), _jsx("path", { d: "M13 15 V49", ...p.bold, strokeWidth: 3.2 })] })),
        },
        kettle: {
            ports: { hot_in: ["top", 21, 21], cold_in: ["left", 5, 32], hot_out: ["bottom", 43, 50], cold_out: ["right", 59, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M5 26 H14 L27 12 H50 Q59 12 59 31 Q59 50 50 50 H5 Z", fill: p.paint("heat", "flat") }), _jsx("path", { d: "M22 28 H58 Q58 48 50 49 H14 V28 Z", ...p.liquid }), _jsx("path", { d: "M14 34 H42 A5 5 0 0 1 42 44 H14 M14 39 H43", ...p.thin }), _jsx("path", { d: "M22 27 H58.5", ...p.thin, strokeDasharray: "4 2.5" }), _jsx("path", { d: "M14 22 V54", ...p.bold, strokeWidth: 3.2 })] })),
        },
        plate: {
            ports: hxPorts(9, 12, 52),
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "16", y: "12", width: "32", height: "40", fill: p.paint("heat") }), _jsx("path", { d: posts(12, 52, [20, 24, 28, 32, 36, 40, 44]), ...p.thin }), _jsx("path", { d: "M5 10 H59 M5 54 H59", ...p.bold }), _jsx("rect", { x: "9", y: "6", width: "7", height: "53", fill: p.paint("mixing") }), _jsx("rect", { x: "48", y: "6", width: "7", height: "53", fill: p.paint("mixing") })] })),
        },
        double_pipe: {
            ports: hxPorts(6, 13, 51),
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M50 20 A12 12 0 0 1 50 44 M14 20 H8 Q6 20 6 24 V32 M14 44 H8 Q6 44 6 40 V32 M56 32 H58", ...p.bold, strokeWidth: 3 }), _jsx("rect", { x: "12", y: "13", width: "38", height: "14", fill: p.paint("heat", "flat") }), _jsx("rect", { x: "12", y: "37", width: "38", height: "14", fill: p.paint("heat", "flat") }), _jsx("path", { d: "M28 27 V37 H34 V27", fill: p.paint("heat") }), _jsx("path", { d: "M12 18 H50 M12 22 H50 M12 42 H50 M12 46 H50", ...p.thin })] })),
        },
        spiral: {
            ports: hxPorts(11, 14, 50),
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("circle", { cx: "32", cy: "32", r: "21", fill: p.paint("heat", "ball") }), _jsx("path", { d: "M32 32 A3.5 3.5 0 0 1 39 32 A7 7 0 0 1 25 32 A10.5 10.5 0 0 1 46 32 A14 14 0 0 1 18 32 A17 17 0 0 1 49 25", ...p.bold })] })),
        },
        air_cooled: {
            ports: hxPorts(5, 20, 40),
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M10 40 V61 M54 40 V61", ...p.bold }), _jsx("rect", { x: "5", y: "20", width: "54", height: "20", fill: p.paint("heat", "flat") }), _jsx("path", { d: `${posts(20, 40, [12, 17, 22, 27, 32, 37, 42, 47, 52])} ${rows(5, 59, [30])}`, ...p.thin }), _jsx("path", { d: "M28 51 Q20 44 13 50 Q20 56 28 51 Q36 58 43 52 Q36 46 28 51 Z", fill: p.paint("mixing", "flat") })] })),
        },
    },
    valve: {
        control: valve((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M32 36 V17", ...p.bold }), _jsx("path", { d: "M20 18 A12 11 0 0 1 44 18 Z", fill: p.paint("rotating") }), bowtie(p)] }))),
        gate: valve((p) => (_jsxs(_Fragment, { children: [bowtie(p), _jsx("path", { d: "M26 12 H38 V44 H26 Z", fill: p.paint("rotating") }), _jsx("ellipse", { cx: "32", cy: "8", rx: "14", ry: "4", fill: p.paint("mixing", "flat") }), _jsx("path", { d: "M32 20 V44", ...p.bold })] }))),
        globe: valve((p) => _jsxs(_Fragment, { children: [_jsx("path", { d: "M32 36 V13 M22 13 H42", ...p.bold }), bowtie(p), _jsx("circle", { cx: "32", cy: "36", r: "6.5", fill: "currentColor", stroke: "none" })] })),
        ball: valve((p) => _jsxs(_Fragment, { children: [_jsx("path", { d: "M32 30 V17 H50", ...p.bold, strokeWidth: 3 }), bowtie(p), _jsx("circle", { cx: "32", cy: "36", r: "9", fill: p.paint("mixing", "ball") })] })),
        butterfly: valve((p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "9", y: "25", width: "46", height: "22", fill: p.paint("rotating", "flat") }), _jsx("path", { d: "M9 21 V51 M55 21 V51 M32 36 V12 M25 12 H39", ...p.bold }), _jsx("path", { d: "M20 46 L44 26", ...p.bold, strokeWidth: 3.4 }), dots([[32, 36]], 3.2)] }))),
        check: valve((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M9 23 L50 36 L9 49 Z", fill: p.paint("rotating", "flat") }), _jsx("path", { d: "M9 21 V51 M50 21 V51 M50 36 H55", ...p.bold }), _jsx("path", { d: "M18 13 H45 M39 7.5 L45 13 L39 18.5", ...p.bold })] }))),
    },
    pump: {
        centrifugal: pump((p) => (_jsxs(_Fragment, { children: [pumpBase(p), _jsx("path", { d: "M30 11 H57 V25 H42 L30 30 Z", fill: p.paint("rotating", "flat") }), _jsx("circle", { cx: "30", cy: "36", r: "19", fill: p.paint("rotating", "ball") }), _jsx("path", { d: "M57 8 V28 M30 30 Q38 27 41 31 M36 36 Q39 43 35 47 M30 42 Q22 45 19 41 M24 36 Q21 29 25 25", ...p.bold }), _jsx("circle", { cx: "30", cy: "36", r: "6", fill: p.paint("mixing", "ball") })] }))),
        gear: pump((p) => (_jsxs(_Fragment, { children: [pumpBase(p), _jsx("path", { d: "M11 30 Q11 13 28 13 H57 V23 H49 V40 Q49 52 30 52 Q11 52 11 40 Z", fill: p.paint("rotating", "flat") }), _jsx("path", { d: gear(30, 25.5, 6.5, 9.2, 0), fill: p.paint("mixing", "flat") }), _jsx("path", { d: gear(30, 42, 6.5, 9.2, Math.PI / 8), fill: p.paint("mixing", "flat") }), dots([[30, 25.5], [30, 42]], 2)] }))),
        piston: pump((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M6 57 H58", ...p.bold }), _jsx("path", { d: "M44 24 V18 H57", ...p.bold, strokeWidth: 3 }), _jsx("rect", { x: "6", y: "24", width: "36", height: "25", fill: p.paint("rotating", "flat") }), _jsx("rect", { x: "24", y: "24", width: "7", height: "25", fill: p.paint("mixing") }), _jsx("path", { d: "M31 36 H52 M12 49 V57 M36 49 V57", ...p.bold }), _jsx("path", { d: "M12 24 V18 H44", ...p.bold, strokeWidth: 3 }), _jsx("circle", { cx: "52", cy: "40", r: "8", fill: p.paint("mixing", "ball") }), dots([[52, 36]], 2.5)] })), 6),
        diaphragm: pump((p) => (_jsxs(_Fragment, { children: [pumpBase(p), _jsx("path", { d: "M30 18 H57", ...p.bold, strokeWidth: 3 }), _jsx("path", { d: "M11 24 Q11 18 20 18 H40 Q49 18 49 24 V46 Q49 52 40 52 H20 Q11 52 11 46 Z", fill: p.paint("rotating", "flat") }), _jsx("path", { d: "M30 18 Q18 35 30 52", ...p.bold, strokeWidth: 3 }), _jsx("path", { d: "M27 35 H49 M43 30 V40", ...p.bold })] }))),
        screw: pump((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M10 60 H54 M16 48 V60 M48 48 V60", ...p.bold }), _jsx("path", { d: "M50 26 V11 H57 V25", fill: p.paint("rotating") }), _jsx("rect", { x: "6", y: "24", width: "52", height: "24", rx: "3", fill: p.paint("rotating", "flat") }), _jsx("path", { d: "M8 36 Q12 22 16 36 T24 36 T32 36 T40 36 T48 36 T56 36", ...p.bold }), _jsx("path", { d: "M6 36 H58", ...p.thin })] })), 6),
        vertical_inline: pump((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M44 36 H52 V18 H57", ...p.bold, strokeWidth: 3 }), _jsx("rect", { x: "19", y: "3", width: "22", height: "20", rx: "2", fill: p.paint("mixing") }), _jsx("path", { d: rows(19, 41, [8, 13, 18]), ...p.thin }), _jsx("path", { d: "M26 23 V30 H34 V23", fill: p.paint("mixing") }), _jsx("path", { d: "M12 30 H48 L42 52 H18 Z", fill: p.paint("rotating") }), _jsx("path", { d: "M11 36 H49", ...p.thin }), _jsx("path", { d: "M13 56 H47 M20 52 V56 M40 52 V56", ...p.bold })] }))),
    },
    compressor: {
        centrifugal: casing(),
        axial: casing((p) => _jsx("path", { d: "M19 13 V51 M25 15 V49 M31 17 V47 M37 19 V45 M43 21 V43", ...p.thin })),
        reciprocating,
        screw: screwCompressor,
        blower: {
            ports: { in: ["left", 9, 32], out: ["right", 58, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M16 48 L10 60 H50 L44 48 Z", fill: p.paint("mixing", "flat") }), _jsx("path", { d: "M30 11 A21 21 0 1 0 49 41 H58 V23 H49 A21 21 0 0 0 30 11 Z", fill: p.paint("rotating", "ball") }), _jsx("path", { d: "M30 32 Q24 20 31 16 M30 32 Q41 25 45 31 M30 32 Q36 44 29 48 M30 32 Q18 39 14 33", ...p.bold }), dots([[30, 32]], 3.4)] })),
        },
    },
    polytropic_compressor: {
        staged: casing((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M25.7 13 V51 M38.3 17 V47", ...p.bold }), _jsx("path", { d: "M17 24 L21 40 M30 25 L34 39 M42 27 L46 37", ...p.thin })] }))),
        axial: casing((p) => _jsx("path", { d: "M18 11 L22 32 L18 53 M25 13 L29 32 L25 51 M32 15 L36 32 L32 49 M39 18 L43 32 L39 46", ...p.thin })),
        screw: {
            ...screwCompressor,
            body: (p) => _jsxs(_Fragment, { children: [screwCompressor.body(p), _jsx("path", { d: "M4 54 H60 M14 49 V54 M50 49 V54", ...p.bold })] }),
        },
    },
    multistage_compressor: {
        // The casings with the intercooler between them.
        two_stage: {
            ports: { in: ["left", 6, 38], out: ["right", 58, 38] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M22 26 V12 H42 V24", ...p.bold }), shaft(p, 38), _jsx("polygon", { points: "6,19 27,27 27,49 6,57", fill: p.paint("rotating", "flat") }), _jsx("polygon", { points: "36,22 58,29 58,47 36,54", fill: p.paint("rotating", "flat") }), _jsx("circle", { cx: "32", cy: "12", r: "8", fill: p.paint("heat", "ball") }), _jsx("path", { d: "M41 3 L23 21 M23 14.5 V21 H29.5", ...p.cold, ...slim(p) })] })),
        },
        three_stage: {
            ports: { in: ["left", 4, 38], out: ["right", 60, 38] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M15 24 V12 H29 V24 M35 24 V12 H49 V26", ...p.bold }), shaft(p, 38), _jsx("polygon", { points: "4,20 18,25 18,51 4,56", fill: p.paint("rotating", "flat") }), _jsx("polygon", { points: "24,22 39,27 39,49 24,54", fill: p.paint("rotating", "flat") }), _jsx("polygon", { points: "45,25 60,30 60,46 45,51", fill: p.paint("rotating", "flat") }), _jsx("circle", { cx: "22", cy: "12", r: "6", fill: p.paint("heat", "ball") }), _jsx("circle", { cx: "42", cy: "12", r: "6", fill: p.paint("heat", "ball") })] })),
        },
        reciprocating: {
            ports: { in: ["left", 4, 38], out: ["right", 60, 38] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M14 24 V11 H50 V24", ...p.bold }), _jsx("rect", { x: "4", y: "24", width: "20", height: "28", fill: p.paint("rotating", "flat") }), _jsx("rect", { x: "42", y: "28", width: "18", height: "20", fill: p.paint("rotating", "flat") }), _jsx("path", { d: "M13 38 H50", ...p.bold }), _jsx("path", { d: "M13 24 V52 M50 28 V48", ...p.bold, strokeWidth: 3.4 }), _jsx("circle", { cx: "33", cy: "38", r: "8", fill: p.paint("mixing", "ball") }), dots([[33, 34]], 2.4), _jsx("circle", { cx: "32", cy: "11", r: "7", fill: p.paint("heat", "ball") })] })),
        },
    },
    expander: {
        // The gas expands, so the casing opens towards the outlet.
        turbine: turbine((p) => _jsx("path", { d: "M21 24 V40 M29 22 V42 M37 19 V45 M45 16 V48", ...p.thin })),
        generator: {
            ports: { in: ["left", 6, 32], out: ["right", 38, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M30 24 H46", ...p.bold, strokeWidth: 3 }), _jsx("polygon", { points: "6,23 38,11 38,53 6,41", fill: p.paint("rotating", "flat") }), _jsx("circle", { cx: "51", cy: "19", r: "11", fill: p.paint("mixing", "ball") }), _jsx("path", { d: "M55 15.5 A5 5 0 1 0 56 20 H52", ...p.bold })] })),
        },
        radial: {
            ports: { in: ["left", 11, 32], out: ["right", 53, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("circle", { cx: "32", cy: "32", r: "21", fill: p.paint("rotating", "ball") }), _jsx("path", { d: Array.from({ length: 8 }, (_, i) => {
                            const a = (i * Math.PI) / 4;
                            const at = (r, b) => `${(32 + r * Math.cos(b)).toFixed(1)} ${(32 + r * Math.sin(b)).toFixed(1)}`;
                            return `M${at(6, a)} L${at(17, a + 0.45)}`;
                        }).join(" "), ...p.bold }), _jsx("circle", { cx: "32", cy: "32", r: "6", fill: p.paint("mixing", "ball") })] })),
        },
    },
    pipe: {
        straight: {
            ports: { in: ["left", 7, 32], out: ["right", 57, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "9", y: "25", width: "46", height: "14", fill: p.paint("mixing", "flat") }), _jsx("path", { d: "M9 19 V45 M55 19 V45", ...p.bold, strokeWidth: 3.6 }), _jsx("path", { d: "M22 32 H42 M37 28.5 L42 32 L37 35.5", ...p.thin })] })),
        },
        insulated: {
            ports: { in: ["left", 5, 32], out: ["right", 59, 32] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "5", y: "27", width: "54", height: "10", fill: p.paint("mixing", "flat") }), _jsx("rect", { x: "12", y: "18", width: "40", height: "28", fill: p.paint("vessel", "flat") }), _jsx("path", { d: "M12 26 L20 18 M12 36 L30 18 M12 46 L40 18 M22 46 L50 18 M32 46 L52 26 M42 46 L52 36", ...p.thin })] })),
        },
        expansion_loop: {
            ports: { in: ["left", 4, 32], out: ["right", 60, 32] },
            body: (p) => (_jsx("path", { d: "M4 27 H15 V8 H49 V27 H60 V37 H39 V18 H25 V37 H4 Z", fill: p.paint("mixing", "flat") })),
        },
    },
    conversion_reactor: {
        fixed_bed: reactor((p) => _jsx("path", { d: `${rows(15, 49, [19, 43])} ${cross(15, 49, 19, 43)}`, ...p.bold })),
        multi_bed: reactor((p) => (_jsx("path", { d: `${rows(15, 49, [15, 24, 28, 37, 41, 49])} M15 24 L24 15 M24 24 L33 15 M33 24 L42 15 M42 24 L49 17 M15 37 L24 28 M24 37 L33 28 M33 37 L42 28 M42 37 L49 30`, ...p.thin }))),
        multitubular: reactor((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: rows(15, 49, [16, 45]), ...p.bold }), _jsx("path", { d: posts(16, 45, [20, 24, 28, 32, 36, 40, 44]), ...p.thin })] }))),
        fluidised_bed: {
            ports: { in: ["left", 11, 18], out: ["right", 46, 46] },
            body: (p) => (_jsxs(_Fragment, { children: [legs(p, 22, 42, 48), _jsx("path", { d: "M11 13 Q11 4 32 4 Q53 4 53 13 V21 L46 30 V50 Q46 57 32 57 Q18 57 18 50 V30 L11 21 Z", fill: p.paint("reactor") }), _jsx("path", { d: "M18 48 H46", ...p.bold, strokeDasharray: "3 2.4" }), _jsx("path", { d: "M18 31 Q22 27 25 31 T32 31 T39 31 T46 31", ...p.thin }), dots([[23, 36], [31, 35], [40, 36], [27, 40], [36, 40], [22, 44], [32, 44.5], [41, 44], [27, 23], [37, 20]], 1.7)] })),
        },
        bubble_column: reactor((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M16 18 H48 V49 A16 7 0 0 1 16 49 Z", ...p.liquid }), _jsx("path", { d: "M15 18 H49 M22 49 H42", ...p.bold }), [[25, 43, 2], [35, 44, 2.4], [30, 35, 2.8], [40, 34, 2.2], [23, 29, 2.4], [35, 25, 3]].map(([x, y, r]) => _jsx("circle", { cx: x, cy: y, r: r, ...p.thin }, `${x}-${y}`))] }))),
    },
    equilibrium_reactor: markedReactors(equilibriumMark),
    gibbs_reactor: markedReactors(gibbsMark),
    yield_reactor: markedReactors(yieldMark),
    cstr: {
        stirred: {
            ports: CSTR_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [legs(p, 19, 45, 50), up(p, "reactor", 13, 51, 9, 58, 7), _jsx("path", { d: "M14 25 H50 V51 A18 6 0 0 1 14 51 Z", ...p.liquid }), _jsx("path", { d: "M13 25 H51", ...p.thin }), motor(p, 32, 1), agitator(p, 32, 9, 42, 11)] })),
        },
        jacketed: {
            ports: { in: ["left", 14, 21], out: ["right", 56, 48] },
            body: (p) => (_jsxs(_Fragment, { children: [jacket(p, 8, 56, 26, 63), up(p, "reactor", 14, 50, 9, 57, 7), _jsx("path", { d: "M8 34 H14 M50 34 H56 M8 42 H14 M50 42 H56", ...p.thin }), motor(p, 32, 1), agitator(p, 32, 9, 40, 11)] })),
        },
        coil: {
            ports: CSTR_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [legs(p, 19, 45, 50), up(p, "reactor", 13, 51, 9, 58, 7), motor(p, 32, 1), _jsx("path", { d: "M32 9 V30", ...p.bold }), _jsx("path", { d: "M23 26 L32 30 L41 26", ...p.bold, strokeWidth: 3 }), _jsx("path", { d: "M51 37 H18 Q14.5 39 18 41 H46 Q49.5 43 46 45 H18 Q14.5 47 18 49 H51", ...p.hot })] })),
        },
        open_tank: {
            ports: { in: ["left", 13, 21], out: ["right", 51, 48] },
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: "M13 14 V58 H51 V14", fill: p.paint("reactor") }), _jsx("path", { d: "M14 26 H50 V57 H14 Z", ...p.liquid }), _jsx("path", { d: "M13 26 Q18 23 22.5 26 T32 26 T41.5 26 T51 26", ...p.thin }), _jsx("path", { d: "M9 14 H17 M47 14 H55 M9 58 H55 M18 30 V52 M46 30 V52", ...p.bold }), motor(p, 32, 3), agitator(p, 32, 11, 45, 10)] })),
        },
    },
    pfr: {
        empty_tube: tube((p) => _jsx("path", { d: "M16 32 H46 M39 26 L46 32 L39 38", ...p.bold })),
        packed_tube: tube((p) => _jsx("path", { d: `${cross(10, 24.7, 20, 44)} ${cross(24.7, 39.3, 20, 44)} ${cross(39.3, 54, 20, 44)}`, ...p.thin })),
        multitubular: tube((p) => (_jsxs(_Fragment, { children: [_jsx("path", { d: rows(12, 52, [24.5, 29.5, 34.5, 39.5]), ...p.thin }), _jsx("path", { d: "M11 17 V47 M53 17 V47", ...p.bold, strokeWidth: 3.2 })] }))),
        jacketed: {
            ports: PFR_PORTS,
            body: (p) => (_jsxs(_Fragment, { children: [_jsx("rect", { x: "12", y: "14", width: "40", height: "36", rx: "2", fill: p.paint("heat", "flat") }), _jsx("rect", { x: "4", y: "24", width: "56", height: "16", fill: p.paint("reactor", "flat") }), _jsx("path", { d: "M18 32 H44 M38 28 L44 32 L38 36", ...p.bold }), _jsx("path", { d: "M19 14 V9 M45 50 V55", ...p.bold, strokeWidth: 3 })] })),
        },
        coil: {
            ports: { in: ["left", 4, 32], out: ["right", 60, 32] },
            body: (p) => (_jsx("path", { d: "M4 28 H10 V16 Q10 8 17 8 Q24 8 24 16 V46 Q24 49 26.5 49 Q29 49 29 46 V16 Q29 8 36 8 Q43 8 43 16 V46 Q43 49 45.5 49 Q48 49 48 46 V28 H60 V36 H55 V48 Q55 56 45.5 56 Q36 56 36 48 V18 Q36 15 36 18 V48 Q36 56 26.5 56 Q17 56 17 48 V18 Q17 15 17 18 V36 H4 Z", fill: p.paint("reactor", "flat") })),
        },
    },
    shortcut_column: {
        shortcut: column("shortcut", COLUMN_PORTS),
        trays: column("trays", COLUMN_PORTS),
        packed: column("packed", COLUMN_PORTS),
    },
    distillation_column: { ...columnFamily("trays"), ...columnFamily("packed"), ...columnFamily("structured") },
};
/** Drawings the unit's own data chooses (heat direction, condenser, reboiler); not offered to the user. */
const DERIVED = /_(cooling|partial|thermosiphon)$/;
/** Subtypes the user can choose for a unit type, in order; the first is the default. */
export const subtypesOf = (type) => Object.keys(EQUIPMENT[type] ?? {}).filter((k) => !DERIVED.test(k));
