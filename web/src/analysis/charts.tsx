import { useId, useState, type Ref } from "react";
import { useTranslation } from "react-i18next";
import { formatExponent, formatNumber } from "@/lib/format";

export type XYPoint = [number, number];
export interface Line { id: string; name: string; color: string; points: XYPoint[]; dashed?: boolean; /** Separate points, e.g. measured data. */ dots?: boolean; /** Left out of the legend. */ quiet?: boolean; segments?: XYPoint[][]; right?: boolean }
export interface Mark { x: number; y: number; label: string }
export type AxisOptions = { min?: number; max?: number; log?: boolean };

export const isNumber = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value);

/** Split at an absent coordinate without removing that row from the source. */
export function lineSegments(x: readonly (number | null | undefined)[], y: readonly (number | null | undefined)[]) {
  const segments: XYPoint[][] = [];
  let segment: XYPoint[] | undefined;
  x.forEach((a, index) => {
    const b = y[index];
    if (!isNumber(a) || !isNumber(b)) {
      segment = undefined;
      return;
    }
    if (!segment) segments.push(segment = []);
    segment.push([a, b]);
  });
  return segments;
}

function pointSymbol(index: number) {
  return ["●", "■", "▲", "◆", "✚", "✕", "▼", "★"][index] ?? String(index + 1);
}

function niceTicks(min: number, max: number, count: number): number[] {
  const raw = (max - min || 1) / count;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => s >= raw);
  if (!step || !Number.isFinite(step)) return [min, max];
  const out: number[] = [];
  for (let v = Math.ceil(min / step - 1e-9) * step; v <= max + 1e-9 * step && out.length < 12; v += step) out.push(Number(v.toPrecision(12)));
  return [...new Set(out)];
}

const identity = (v: number) => v;

function axis(values: number[], options?: AxisOptions, range?: [number, number]) {
  const scale = options?.log ? Math.log10 : identity;
  const invert = options?.log ? (v: number) => 10 ** v : identity;
  let lo = Infinity, hi = -Infinity;
  for (const value of values) {
    const v = scale(value);
    lo = Math.min(lo, v);
    hi = Math.max(hi, v);
  }
  if (!Number.isFinite(lo)) [lo, hi] = [0, 1];
  const pad = ((hi - lo) || (options?.log ? 1 : Math.abs(hi) || 1)) * 0.06;
  let min = options?.min === undefined ? lo - pad : scale(options.min);
  let max = options?.max === undefined ? hi + pad : scale(options.max);
  if (options?.min === undefined && min >= max) min = max - (pad || 1);
  if (options?.max === undefined && max <= min) max = min + (pad || 1);
  if (range) [min, max] = range.map(scale);
  const position = (v: number) => (scale(v) / 2 - min / 2) / (max / 2 - min / 2);
  const ticks = options?.log && max - min >= 1
    ? Array.from({ length: Math.ceil((Math.floor(max) - Math.ceil(min) + 1) / Math.ceil((max - min) / 5)) },
      (_, i) => 10 ** (Math.ceil(min) + i * Math.ceil((max - min) / 5)))
    : niceTicks(min, max, 5).map(invert);
  return { position, ticks, middle: invert(min / 2 + max / 2), at: (fraction: number) => invert(min * (1 - fraction) + max * fraction) };
}

/** Thin only the drawing. Preserve segment boundaries and order, with local Y extrema. */
export function displaySegments(segments: XYPoint[][], budget = 600): XYPoint[][] {
  const total = segments.reduce((n, segment) => n + segment.length, 0);
  if (total <= budget) return segments;
  const buckets = Math.max(1, Math.floor(budget / 8));
  const step = Math.ceil(total / buckets);
  const stride = Math.ceil(segments.length / buckets);
  return segments.flatMap((segment, index) => {
    if (index % stride !== 0 && index !== segments.length - 1 && segment.length < step) return [];
    if (segment.length <= 4) return [segment];
    const picked: XYPoint[] = [];
    for (let start = 0; start < segment.length; start += step) {
      const end = Math.min(segment.length, start + step) - 1;
      let low = start, high = start;
      for (let i = start + 1; i <= end; i++) {
        if (segment[i][1] < segment[low][1]) low = i;
        if (segment[i][1] > segment[high][1]) high = i;
      }
      for (const i of new Set([start, Math.min(low, high), Math.max(low, high), end])) picked.push(segment[i]);
    }
    return [picked];
  });
}

const decimals = (ticks: number[]) =>
  Math.max(0, ...ticks.map((v) => (String(Number(v.toPrecision(6))).split(".")[1] ?? "").length));

function Legend({ lines, inspect }: { lines: Line[]; inspect: boolean }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-0.5 text-xs text-muted" aria-hidden>
      {lines.filter((l) => !l.quiet).map((l, i) => (
        <li key={l.id} className={inspect ? "flex min-w-0 items-center gap-1.5 break-all" : "flex items-center gap-1.5"}>
          {inspect ? <span style={{ color: l.color }}>{pointSymbol(i)}</span> : l.dots ? <svg width={18} height={8}><circle cx={9} cy={4} r={3} fill="var(--opd-surface)" stroke={l.color} strokeWidth={1.75} /></svg>
            : <svg width={18} height={4}><line x1={0} x2={18} y1={2} y2={2} stroke={l.color} strokeWidth={2} strokeDasharray={l.dashed ? "4 3" : undefined} /></svg>}
          {l.name}
        </li>
      ))}
    </ul>
  );
}

/** Lines with their own x values on common axes; the pointer shows the nearest point of every line. */
export function XYChart({ title, xLabel, yLabel, yRightLabel, lines, marks = [], xRange, yRange, square = false, inspect = false,
  integerX = false, xValues, xOptions, yOptions, rightOptions, grid = true, legend = true, svgRef, thin = false }: {
  title: string; xLabel: string; yLabel: string; lines: Line[]; marks?: Mark[];
  xRange?: [number, number]; yRange?: [number, number]; square?: boolean; inspect?: boolean; integerX?: boolean;
  xValues?: readonly (number | null | undefined)[];
  yRightLabel?: string; xOptions?: AxisOptions; yOptions?: AxisOptions; rightOptions?: AxisOptions;
  grid?: boolean; legend?: boolean; svgRef?: Ref<SVGSVGElement>; thin?: boolean;
}) {
  const { i18n } = useTranslation();
  const lang = i18n.resolvedLanguage;
  const clip = useId();
  const [hover, setHover] = useState<number | null>(null);
  const [pointIndex, setPointIndex] = useState(0);
  const W = square ? 480 : 620, H = square ? 460 : 380;
  const xData = xValues?.filter(isNumber) ?? lines.flatMap(l => l.points.map(p => p[0]));
  const xAxis = axis(xData, xOptions, xRange);
  const yAxis = axis(lines.filter(l => !l.right).flatMap(l => l.points.map(p => p[1])), yOptions, yRange);
  const rightAxis = yRightLabel ? axis(lines.filter(l => l.right).flatMap(l => l.points.map(p => p[1])), rightOptions) : undefined;
  const stageTicks = integerX && !xOptions?.log ? [...new Set(xData)] : [];
  const inPlot = (v: number) => v >= -1e-9 && v <= 1 + 1e-9;
  const xt = stageTicks.length ? (stageTicks.length <= 6 ? stageTicks : xAxis.ticks.filter(Number.isInteger))
    .filter(n => inPlot(xAxis.position(n))) : xAxis.ticks;
  const yt = yAxis.ticks;
  // Long numbers, such as a pressure in Pa, need a wider margin than the 62 of the others.
  const tickText = (v: number, ticks: number[]) =>
    inspect && v !== 0 && (Math.abs(v) < 1e-4 || Math.abs(v) >= 1e7)
      ? formatExponent(v, lang, 3) : formatNumber(v, lang, decimals(ticks));
  const longest = Math.max(0, ...yt.map((v) => tickText(v, yt).length));
  const xPadding = inspect ? Math.max(16, 4 + 3.5 * (xt.length ? tickText(xt.at(-1)!, xt).length : 0)) : 16;
  const rightMargin = rightAxis ? Math.max(62, 28 + 6.7 * Math.max(0, ...rightAxis.ticks.map(v => tickText(v, rightAxis.ticks).length))) : xPadding;
  const m = { l: Math.max(62, 28 + 6.7 * longest), r: rightMargin, t: 12, b: 44 };
  const sx = (v: number) => m.l + xAxis.position(v) * (W - m.l - m.r);
  const sy = (v: number, right?: boolean) => m.t + (1 - (right && rightAxis ? rightAxis : yAxis).position(v)) * (H - m.t - m.b);
  const drawing = lines.map(l => {
    const segments = l.segments ?? [l.points];
    return thin ? displaySegments(segments) : segments;
  });
  const nearest = (l: Line, x: number) => l.points.reduce((a, b) => (Math.abs(b[0] - x) < Math.abs(a[0] - x) ? b : a));
  const text = { fontSize: 11, fill: "var(--opd-text-muted)" };
  const count = inspect ? lines.reduce((n, line) => n + line.points.length, 0) : 0;
  let index = pointIndex < count ? pointIndex : 0;
  const activeLine = inspect ? lines.find(line => {
    if (index < line.points.length) return true;
    index -= line.points.length;
    return false;
  }) : undefined;
  const active = activeLine?.points[index];
  const readout = active && `${activeLine!.name} · ${xLabel} ${active[0].toLocaleString(lang, { maximumSignificantDigits: 6 })} · ${activeLine!.right ? yRightLabel : yLabel} ${active[1].toLocaleString(lang, { maximumSignificantDigits: 6 })}`;
  return (
    <figure className="relative m-0 flex flex-col gap-2" style={{ maxWidth: W * 1.2 }}>
      {legend && <Legend lines={lines} inspect={inspect} />}
      <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={title}>
        <clipPath id={clip}><rect x={m.l} y={m.t} width={W - m.l - m.r} height={H - m.t - m.b} /></clipPath>
        {yt.map((v) => (
          <g key={v}>
            {grid && <line x1={m.l} x2={W - m.r} y1={sy(v)} y2={sy(v)} stroke="var(--opd-border)" />}
            <text x={m.l - 8} y={sy(v)} dy="0.32em" textAnchor="end" fontFamily="var(--opd-font-num)" {...text}>{tickText(v, yt)}</text>
          </g>
        ))}
        {xt.map((v) => (
          <g key={v}>
            <line x1={sx(v)} x2={sx(v)} y1={H - m.b} y2={H - m.b + 4} stroke="var(--opd-border-strong)" />
            <text x={sx(v)} y={H - m.b + 17} textAnchor="middle" fontFamily="var(--opd-font-num)" {...text}>{tickText(v, xt)}</text>
          </g>
        ))}
        <line x1={m.l} x2={W - m.r} y1={H - m.b} y2={H - m.b} stroke="var(--opd-border-strong)" />
        <text data-axis-label="" x={(m.l + W - m.r) / 2} y={H - 6} textAnchor="middle" {...text}>{xLabel}</text>
        <text data-axis-label="" transform={`translate(12 ${(m.t + H - m.b) / 2}) rotate(-90)`} textAnchor="middle" {...text}>{yLabel}</text>
        {rightAxis && <>
          {rightAxis.ticks.map(v => <text key={v} x={W - m.r + 8} y={sy(v, true)} dy="0.32em"
            fontFamily="var(--opd-font-num)" {...text}>{tickText(v, rightAxis.ticks)}</text>)}
          <text data-axis-label="" transform={`translate(${W - 12} ${(m.t + H - m.b) / 2}) rotate(90)`} textAnchor="middle" {...text}>{yRightLabel}</text>
        </>}
        <g clipPath={`url(#${clip})`}>
          {lines.map((l, j) => !l.dots &&
            drawing[j].map((segment, i) => (!l.segments || segment.length > 1) &&
              <polyline key={`${l.id}-${i}`} fill="none" stroke={l.color} strokeWidth={2} strokeLinejoin="round" strokeDasharray={l.dashed ? "5 4" : undefined}
                points={segment.map(([x, y]) => `${sx(x)},${sy(y, l.right)}`).join(" ")} />))}
          {inspect && lines.flatMap((l, i) => drawing[i].flatMap((s, j) => s.map(([x, y], k) =>
            <text key={`${l.id}-${j}-${k}`} x={sx(x)} y={sy(y, l.right)} dy="0.33em" textAnchor="middle" fontSize={13}
              fill={l.color} stroke="var(--opd-surface)" strokeWidth={2} paintOrder="stroke">{pointSymbol(i)}</text>)))}
          {!inspect && lines.flatMap((l, j) => l.dots ? drawing[j].flat().map(([x, y], k) => (
            <circle key={`${l.id}-${k}`} cx={sx(x)} cy={sy(y, l.right)} r={3.5} fill="var(--opd-surface)" stroke={l.color} strokeWidth={1.75} />
          )) : [])}
          {hover !== null && <line data-chart-interaction="" x1={sx(hover)} x2={sx(hover)} y1={m.t} y2={H - m.b} stroke="var(--opd-text-subtle)" pointerEvents="none" />}
          {active && <circle data-chart-interaction="" cx={sx(active[0])} cy={sy(active[1], activeLine?.right)} r={8} fill="none" stroke="var(--opd-text)" pointerEvents="none" />}
        </g>
        {marks.map((p, k) => (
          <g key={k}>
            <circle cx={sx(p.x)} cy={sy(p.y)} r={4.5} fill="var(--opd-surface)" stroke="var(--opd-text)" strokeWidth={1.5} />
            <text x={sx(p.x)} y={sy(p.y) + (sy(p.y) > H - m.b - 40 ? -26 : 20)} textAnchor={p.x > xAxis.middle ? "end" : "start"} fontSize={11} fill="var(--opd-text)"
              stroke="var(--opd-surface)" strokeWidth={3} paintOrder="stroke">{p.label}</text>
          </g>
        ))}
        <rect data-chart-interaction="" x={m.l} y={m.t} width={W - m.l - m.r} height={H - m.t - m.b} fill="transparent" onMouseLeave={() => setHover(null)}
          onMouseMove={(e) => {
            const box = e.currentTarget.getBoundingClientRect();
            setHover(xAxis.at((e.clientX - box.left) / box.width));
          }} />
      </svg>
      {hover !== null && (
        <div role="tooltip" className={`pointer-events-none absolute top-8 rounded-sm border border-border bg-surface px-2 py-1 text-xs shadow-[var(--opd-shadow)] ${inspect ? "max-w-[82%] break-all" : ""}`}
          style={hover > xAxis.middle ? { left: "13%" } : { right: "5%" }}>
          {lines.filter((l) => l.points.length > (inspect ? 0 : 2)).map((l) => {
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
      {active && <div className="min-w-0 text-xs">
        {count > 1 && <input type="range" className="w-full accent-accent-strong" min={0} max={count - 1}
          value={pointIndex < count ? pointIndex : 0} aria-label={title} aria-valuetext={readout}
          onChange={event => setPointIndex(event.currentTarget.valueAsNumber)} />}
        <p className="num break-words text-muted" tabIndex={count === 1 ? 0 : undefined}>{readout}</p>
      </div>}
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
