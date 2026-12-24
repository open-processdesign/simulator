import type { SankeyLink, SankeyNode } from "@/engine/bootstrap";

export interface PlacedNode extends SankeyNode { x: number; y: number; height: number }
export interface PlacedLink extends SankeyLink { path: string; width: number; /** Runs back against the process direction, below the drawing: its path is a line to stroke, the others are areas to fill. */ back: boolean; at: [number, number] }
export interface SankeyLayout { nodes: PlacedNode[]; links: PlacedLink[]; width: number; height: number }

export const NODE_WIDTH = 12;
const COLUMN = 84, BODY = 150, GAP = 26, TOP = 26, SIDE = 28, LEAST = 1.5;

/** Links that close a cycle, found by walking the graph from its feeds. */
function backLinks(nodes: SankeyNode[], links: SankeyLink[]): Set<SankeyLink> {
  const out = new Map(nodes.map((n) => [n.id, links.filter((l) => l.source === n.id)]));
  const state = new Map<string, "open" | "done">(), back = new Set<SankeyLink>();
  const walk = (id: string) => {
    state.set(id, "open");
    for (const link of out.get(id) ?? []) {
      const seen = state.get(link.target);
      if (seen === "open") back.add(link);
      else if (!seen) walk(link.target);
    }
    state.set(id, "done");
  };
  const fed = new Set(links.map((l) => l.target));
  for (const n of [...nodes.filter((n) => n.kind === "feed"), ...nodes.filter((n) => n.kind !== "feed" && !fed.has(n.id)), ...nodes]) if (!state.has(n.id)) walk(n.id);
  return back;
}

/** Columns by the longest way from a source, heights and link widths in proportion to the flow, recycles below. */
export function sankeyLayout(nodes: SankeyNode[], all: SankeyLink[]): SankeyLayout {
  const links = all.filter((l) => l.value !== 0);
  const used = nodes.filter((n) => links.some((l) => l.source === n.id || l.target === n.id));
  if (!used.length) return { nodes: [], links: [], width: 0, height: 0 };
  const back = backLinks(used, links);
  const ahead = links.filter((l) => !back.has(l));
  const column = new Map<string, number>();
  const depth = (id: string): number => {
    if (!column.has(id)) column.set(id, Math.max(-1, ...ahead.filter((l) => l.target === id).map((l) => depth(l.source))) + 1);
    return column.get(id)!;
  };
  used.forEach((n) => depth(n.id));
  // A feed or a utility stands just before the first unit it serves.
  for (const n of used) {
    const to = ahead.filter((l) => l.source === n.id).map((l) => column.get(l.target)!);
    if (to.length && !ahead.some((l) => l.target === n.id)) column.set(n.id, Math.min(...to) - 1);
  }
  const size = (list: SankeyLink[]) => list.reduce((sum, l) => sum + Math.abs(l.value), 0);
  const flow = new Map(used.map((n) => [n.id, Math.max(size(links.filter((l) => l.source === n.id)), size(links.filter((l) => l.target === n.id)))]));
  const columns: SankeyNode[][] = [];
  for (const n of used) (columns[column.get(n.id)!] ??= []).push(n);
  for (let k = 0; k < columns.length; k += 1) columns[k] ??= [];
  const scale = BODY / Math.max(...columns.map((c) => c.reduce((sum, n) => sum + flow.get(n.id)!, 0)));
  const widthOf = (l: SankeyLink) => Math.max(LEAST, Math.abs(l.value) * scale);
  const high = (id: string) => Math.max(LEAST, flow.get(id)! * scale,
    ...[links.filter((l) => l.source === id), links.filter((l) => l.target === id)].map((list) => list.reduce((sum, l) => sum + widthOf(l), 0)));
  const y = new Map<string, number>();
  const middle = (id: string) => y.get(id)! + high(id) / 2;
  for (const c of columns) {
    let top = TOP;
    for (const n of c) { y.set(n.id, top); top += high(n.id) + GAP; }
  }
  const starts = new Map<SankeyLink, number>(), ends = new Map<SankeyLink, number>();
  /** Places the links along the sides of the nodes; recycles at the bottom, so that they do not cross the others. */
  const dock = () => {
    for (const n of used) {
      for (const [own, other, at] of [["source", "target", starts], ["target", "source", ends]] as const) {
        let offset = 0;
        for (const l of links.filter((l) => l[own] === n.id).sort((a, b) => Number(back.has(a)) - Number(back.has(b)) || middle(a[other]) - middle(b[other]))) {
          at.set(l, offset + widthOf(l) / 2);
          offset += widthOf(l);
        }
      }
    }
  };
  // Each sweep moves the nodes so that their links run level, then pushes them apart again.
  for (let sweep = 0; sweep < 16; sweep += 1) {
    dock();
    for (const c of sweep % 2 ? [...columns].reverse() : columns) {
      const wanted = new Map(c.map((n) => {
        const near = ahead.filter((l) => l.source === n.id || l.target === n.id).map((l) => [l.source === n.id
          ? y.get(l.target)! + ends.get(l)! - starts.get(l)! : y.get(l.source)! + starts.get(l)! - ends.get(l)!, widthOf(l)]);
        const weight = near.reduce((sum, [, w]) => sum + w, 0);
        return [n.id, weight ? near.reduce((sum, [top, w]) => sum + top * w, 0) / weight : y.get(n.id)!];
      }));
      c.sort((a, b) => wanted.get(a.id)! + high(a.id) / 2 - wanted.get(b.id)! - high(b.id) / 2);
      let free = -Infinity;
      for (const n of c) { y.set(n.id, Math.max(free, wanted.get(n.id)!)); free = y.get(n.id)! + high(n.id) + GAP; }
    }
  }
  dock();
  const rise = TOP - Math.min(...y.values());
  for (const [id, top] of y) y.set(id, top + rise);
  const bottom = Math.max(...used.map((n) => y.get(n.id)! + high(n.id)));
  const margin = SIDE + Math.max(0, ...[...back].map((l) => widthOf(l)));
  const xOf = (id: string) => margin + column.get(id)! * COLUMN;
  let lane = bottom + 24;
  const placed = links.map((l): PlacedLink => {
    const w = widthOf(l), x0 = xOf(l.source) + NODE_WIDTH, x1 = xOf(l.target), y0 = y.get(l.source)! + starts.get(l)!, y1 = y.get(l.target)! + ends.get(l)!;
    if (!back.has(l)) {
      const half = (x0 + x1) / 2;
      return { ...l, width: w, back: false, at: [half, (y0 + y1) / 2], path: `M${x0} ${y0 - w / 2}C${half} ${y0 - w / 2} ${half} ${y1 - w / 2} ${x1} ${y1 - w / 2}v${w}C${half} ${y1 + w / 2} ${half} ${y0 + w / 2} ${x0} ${y0 + w / 2}z` };
    }
    const r = w / 2 + 8, low = lane + w / 2;
    lane += w + 14;
    return { ...l, width: w, back: true, at: [(x0 + x1) / 2, low],
      path: `M${x0} ${y0}a${r} ${r} 0 0 1 ${r} ${r}V${low - r}a${r} ${r} 0 0 1 ${-r} ${r}H${x1}a${r} ${r} 0 0 1 ${-r} ${-r}V${y1 + r}a${r} ${r} 0 0 1 ${r} ${-r}` };
  });
  return { nodes: used.map((n) => ({ ...n, x: xOf(n.id), y: y.get(n.id)!, height: high(n.id) })), links: placed,
    width: 2 * margin + (columns.length - 1) * COLUMN + NODE_WIDTH, height: (back.size ? lane : bottom) + 12 };
}
