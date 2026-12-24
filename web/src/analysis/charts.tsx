import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";

export interface Line { id: string; name: string; color: string; points: [number, number][]; dashed?: boolean; /** Separate points, e.g. measured data. */ dots?: boolean; /** Left out of the legend. */ quiet?: boolean }
export interface Mark { x: number; y: number; label: string }

function niceTicks(min: number, max: number, count: number): number[] {
  const raw = (max - min || 1) / count;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => s >= raw)!;
  const out: number[] = [];
  for (let v = Math.ceil(min / step - 1e-9) * step; v <= max + 1e-9 * step; v += step) out.push(Number(v.toPrecision(12)));
  return out;
}

const decimals = (ticks: number[]) =>
  Math.max(0, ...ticks.map((v) => (String(Number(v.toPrecision(6))).split(".")[1] ?? "").length));

function Legend({ lines }: { lines: Line[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-0.5 text-xs text-muted" aria-hidden>
      {lines.filter((l) => !l.quiet).map((l) => (
        <li key={l.id} className="flex items-center gap-1.5">
          {l.dots ? <svg width={18} height={8}><circle cx={9} cy={4} r={3} fill="var(--opd-surface)" stroke={l.color} strokeWidth={1.75} /></svg>
            : <svg width={18} height={4}><line x1={0} x2={18} y1={2} y2={2} stroke={l.color} strokeWidth={2} strokeDasharray={l.dashed ? "4 3" : undefined} /></svg>}
          {l.name}
        </li>
      ))}
    </ul>
  );
}

/** Lines with their own x values on common axes; the pointer shows the nearest point of every line. */
export function XYChart({ title, xLabel, yLabel, lines, marks = [], xRange, yRange, square = false }: {
  title: string; xLabel: string; yLabel: string; lines: Line[]; marks?: Mark[];
  xRange?: [number, number]; yRange?: [number, number]; square?: boolean;
}) {
  const { i18n } = useTranslation();
  const lang = i18n.resolvedLanguage;
  const clip = useId();
  const [hover, setHover] = useState<number | null>(null);
  const W = square ? 480 : 620, H = square ? 460 : 380;
  const all = lines.flatMap((l) => l.points);
  const span = (values: number[]): [number, number] => {
    const lo = Math.min(...values), hi = Math.max(...values), pad = (hi - lo || Math.abs(hi) || 1) * 0.06;
    return [lo - pad, hi + pad];
  };
  const [x0, x1] = xRange ?? span(all.map((p) => p[0]));
  const [y0, y1] = yRange ?? span(all.map((p) => p[1]));
  const xt = niceTicks(x0, x1, 5), yt = niceTicks(y0, y1, 5);
  // Long numbers, such as a pressure in Pa, need a wider margin than the 62 of the others.
  const longest = Math.max(0, ...yt.map((v) => formatNumber(v, lang, decimals(yt)).length));
  const m = { l: Math.max(62, 28 + 6.7 * longest), r: 16, t: 12, b: 44 };
  const sx = (v: number) => m.l + ((v - x0) / (x1 - x0)) * (W - m.l - m.r);
  const sy = (v: number) => m.t + (1 - (v - y0) / (y1 - y0)) * (H - m.t - m.b);
  const nearest = (l: Line, x: number) => l.points.reduce((a, b) => (Math.abs(b[0] - x) < Math.abs(a[0] - x) ? b : a));
  const text = { fontSize: 11, fill: "var(--opd-text-muted)" };
  return (
    <figure className="relative m-0 flex flex-col gap-2" style={{ maxWidth: W * 1.2 }}>
      <Legend lines={lines} />
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={title}>
        <clipPath id={clip}><rect x={m.l} y={m.t} width={W - m.l - m.r} height={H - m.t - m.b} /></clipPath>
        {yt.map((v) => (
          <g key={v}>
            <line x1={m.l} x2={W - m.r} y1={sy(v)} y2={sy(v)} stroke="var(--opd-border)" />
            <text x={m.l - 8} y={sy(v)} dy="0.32em" textAnchor="end" fontFamily="var(--opd-font-num)" {...text}>{formatNumber(v, lang, decimals(yt))}</text>
          </g>
        ))}
        {xt.map((v) => (
          <g key={v}>
            <line x1={sx(v)} x2={sx(v)} y1={H - m.b} y2={H - m.b + 4} stroke="var(--opd-border-strong)" />
            <text x={sx(v)} y={H - m.b + 17} textAnchor="middle" fontFamily="var(--opd-font-num)" {...text}>{formatNumber(v, lang, decimals(xt))}</text>
          </g>
        ))}
        <line x1={m.l} x2={W - m.r} y1={H - m.b} y2={H - m.b} stroke="var(--opd-border-strong)" />
        <text x={(m.l + W - m.r) / 2} y={H - 6} textAnchor="middle" {...text}>{xLabel}</text>
        <text transform={`translate(12 ${(m.t + H - m.b) / 2}) rotate(-90)`} textAnchor="middle" {...text}>{yLabel}</text>
        <g clipPath={`url(#${clip})`}>
          {lines.filter((l) => !l.dots).map((l) => (
            <polyline key={l.id} fill="none" stroke={l.color} strokeWidth={2} strokeLinejoin="round" strokeDasharray={l.dashed ? "5 4" : undefined}
              points={l.points.map(([x, y]) => `${sx(x)},${sy(y)}`).join(" ")} />
          ))}
        </g>
        {lines.filter((l) => l.dots).flatMap((l) => l.points.map(([x, y], k) => (
          <circle key={`${l.id}-${k}`} cx={sx(x)} cy={sy(y)} r={3.5} fill="var(--opd-surface)" stroke={l.color} strokeWidth={1.75} />
        )))}
        {marks.map((p, k) => (
          <g key={k}>
            <circle cx={sx(p.x)} cy={sy(p.y)} r={4.5} fill="var(--opd-surface)" stroke="var(--opd-text)" strokeWidth={1.5} />
            <text x={sx(p.x)} y={sy(p.y) + (sy(p.y) > H - m.b - 40 ? -26 : 20)} textAnchor={p.x > (x0 + x1) / 2 ? "end" : "start"} fontSize={11} fill="var(--opd-text)"
              stroke="var(--opd-surface)" strokeWidth={3} paintOrder="stroke">{p.label}</text>
          </g>
        ))}
        {hover !== null && <line x1={sx(hover)} x2={sx(hover)} y1={m.t} y2={H - m.b} stroke="var(--opd-text-subtle)" pointerEvents="none" />}
        <rect x={m.l} y={m.t} width={W - m.l - m.r} height={H - m.t - m.b} fill="transparent" onMouseLeave={() => setHover(null)}
          onMouseMove={(e) => {
            const box = e.currentTarget.getBoundingClientRect();
            setHover(x0 + ((e.clientX - box.left) / box.width) * (x1 - x0));
          }} />
      </svg>
      {hover !== null && (
        <div role="tooltip" className="pointer-events-none absolute top-8 rounded-sm border border-border bg-surface px-2 py-1 text-xs shadow-[var(--opd-shadow)]"
          style={hover > (x0 + x1) / 2 ? { left: "13%" } : { right: "5%" }}>
          {lines.filter((l) => l.points.length > 2).map((l) => {
            const [x, y] = nearest(l, hover);
            return (
              <div key={l.id} className="flex items-center gap-1.5">
                <span className="inline-block size-2 rounded-full" style={{ background: l.color }} />
                <span className="text-muted">{l.name}</span>
                <span className="num ml-auto pl-3 text-text">{formatNumber(x, lang, 3)} · {formatNumber(y, lang, 3)}</span>
              </div>
            );
          })}
        </div>
      )}
    </figure>
  );
}

export interface TernaryPath { points: number[][]; kind: "curve" | "boundary" | "tie" | "binodal" | "stage" }
export interface TernaryMark { x: number[]; kind: "stable_node" | "unstable_node" | "saddle"; label: string }

/** Triangle with the first component at the top, the second at the lower left and the third at the lower right. */
export function TernaryChart({ title, names, region, paths, marks }: {
  title: string; names: string[]; region: number[][][]; paths: TernaryPath[]; marks: TernaryMark[];
}) {
  const { i18n } = useTranslation();
  const S = 440, top = 44, left = 80, H = (S * Math.sqrt(3)) / 2;
  const at = (x: number[]): [number, number] => [left + S * (x[2] + x[0] / 2), top + H * (1 - x[0])];
  const line = (points: number[][]) => points.map((p) => at(p).map((v) => v.toFixed(1)).join(",")).join(" ");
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
  const arrow = (points: number[][]) => {
    const xy = points.map(at);
    const run = xy.map((p, k) => (k ? Math.hypot(p[0] - xy[k - 1][0], p[1] - xy[k - 1][1]) : 0));
    const total = run.reduce((a, b) => a + b, 0);
    let sum = 0, k = 1;
    while (k < xy.length - 1 && (sum += run[k]) < total / 2) k++;
    if (total < 30) return null;
    const angle = (Math.atan2(xy[k][1] - xy[k - 1][1], xy[k][0] - xy[k - 1][0]) * 180) / Math.PI;
    return <path d="M-5,-3.5 L4,0 L-5,3.5 Z" transform={`translate(${xy[k][0]} ${xy[k][1]}) rotate(${angle})`} fill="var(--opd-series-1)" />;
  };
  return (
    <figure className="m-0 max-w-2xl">
      <svg viewBox={`0 0 ${S + 2 * left} ${H + top + 44}`} className="w-full" role="img" aria-label={title}>
        {region.map((points, k) => <polygon key={k} points={line(points)} fill="var(--opd-series-2)" opacity={0.1} />)}
        {grid.flatMap((g) => [[[g, 1 - g, 0], [g, 0, 1 - g]], [[1 - g, g, 0], [0, g, 1 - g]], [[1 - g, 0, g], [0, 1 - g, g]]]
          .map((ends, k) => <polyline key={`${g}-${k}`} points={line(ends)} stroke="var(--opd-border)" fill="none" />))}
        {paths.map((p, k) => <polyline key={k} points={line(p.points)} fill="none" strokeLinejoin="round" {...look[p.kind]} />)}
        {paths.map((p, k) => (p.kind === "curve" ? <g key={k}>{arrow(p.points)}</g> : null))}
        <polygon points={line(corner)} fill="none" stroke="var(--opd-border-strong)" strokeWidth={1.5} />
        {grid.map((g) => {
          const [x, y] = at([g, 1 - g, 0]);
          return <text key={g} x={x - 8} y={y} dy="0.32em" textAnchor="end" fontSize={10} fill="var(--opd-text-subtle)" fontFamily="var(--opd-font-num)">{formatNumber(g, i18n.resolvedLanguage, 1)}</text>;
        })}
        {names.map((n, k) => {
          const [x, y] = at(corner[k]);
          return <text key={n} x={x} y={k ? y + 34 : y - 26} textAnchor="middle" fontSize={13} fontWeight={600} fill="var(--opd-text)">{n}</text>;
        })}
        {marks.map((p, k) => {
          const [x, y] = at(p.x);
          const right = p.x[2] >= p.x[1];
          const vertex = p.x.findIndex((v) => v > 0.999);
          const [dx, dy, anchor] = vertex === 0 ? [0, -12, "middle"] : vertex > 0 ? [0, 19, "middle"] : right ? [10, 4, "start"] : [-10, 4, "end"];
          return (
            <g key={k}>
              <circle cx={x} cy={y} r={5} strokeWidth={1.8} stroke="var(--opd-text)"
                fill={p.kind === "stable_node" ? "var(--opd-text)" : p.kind === "unstable_node" ? "var(--opd-accent)" : "var(--opd-surface)"} />
              <text x={x + (dx as number)} y={y + (dy as number)} textAnchor={anchor as "start"} fontSize={11} fontFamily="var(--opd-font-num)"
                fill="var(--opd-text)" stroke="var(--opd-surface)" strokeWidth={3} paintOrder="stroke">{p.label}</text>
            </g>
          );
        })}
      </svg>
    </figure>
  );
}
