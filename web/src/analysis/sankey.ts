import type { SankeyLink, SankeyNode } from "@/engine/bootstrap";

export interface PlacedNode extends SankeyNode { x: number; y: number; height: number }
export interface PlacedLink extends SankeyLink { path: string; width: number; /** Runs back against the process direction, below the drawing. */ back: boolean; at: [number, number] }
export interface SankeyLayout { nodes: PlacedNode[]; links: PlacedLink[]; width: number; height: number }

export const NODE_WIDTH = 12;
const COLUMN = 118, BODY = 300, GAP = 30, TOP = 26, SIDE = 34, LEAST = 1.5;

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
  // Each sweep moves the nodes towards the weighted middle of their neighbours, then pushes them apart again.
  for (let sweep = 0; sweep < 12; sweep += 1) {
    for (const c of sweep % 2 ? [...columns].reverse() : columns) {
      const wanted = new Map(c.map((n) => {
        const near = ahead.filter((l) => l.source === n.id || l.target === n.id).map((l) => [middle(l.source === n.id ? l.target : l.source), widthOf(l)]);
        const weight = near.reduce((sum, [, w]) => sum + w, 0);
        return [n.id, (weight ? near.reduce((sum, [m, w]) => sum + m * w, 0) / weight : middle(n.id)) - high(n.id) / 2];
      }));
      c.sort((a, b) => wanted.get(a.id)! + high(a.id) / 2 - wanted.get(b.id)! - high(b.id) / 2);
      let free = TOP;
      for (const n of c) { y.set(n.id, Math.max(free, wanted.get(n.id)!)); free = y.get(n.id)! + high(n.id) + GAP; }
    }
  }
  const bottom = Math.max(...used.map((n) => y.get(n.id)! + high(n.id)));
  const margin = SIDE + Math.max(0, ...[...back].map((l) => widthOf(l)));
  const xOf = (id: string) => margin + column.get(id)! * COLUMN;

  const starts = new Map<SankeyLink, number>(), ends = new Map<SankeyLink, number>();
  for (const n of used) {
    // Recycles leave and arrive at the bottom of a node, so that they do not cross the other links.
    const order = (list: SankeyLink[], other: "source" | "target") =>
      [...list].sort((a, b) => Number(back.has(a)) - Number(back.has(b)) || middle(a[other]) - middle(b[other]));
    let at = y.get(n.id)!;
    for (const l of order(links.filter((l) => l.source === n.id), "target")) { starts.set(l, at + widthOf(l) / 2); at += widthOf(l); }
    at = y.get(n.id)!;
    for (const l of order(links.filter((l) => l.target === n.id), "source")) { ends.set(l, at + widthOf(l) / 2); at += widthOf(l); }
  }
  let lane = bottom + 24;
  const placed = links.map((l): PlacedLink => {
    const w = widthOf(l), x0 = xOf(l.source) + NODE_WIDTH, x1 = xOf(l.target), y0 = starts.get(l)!, y1 = ends.get(l)!;
    if (!back.has(l)) {
      const half = (x0 + x1) / 2;
      return { ...l, width: w, back: false, at: [half, (y0 + y1) / 2], path: `M${x0} ${y0}C${half} ${y0} ${half} ${y1} ${x1} ${y1}` };
    }
    const r = w / 2 + 8, low = lane + w / 2;
    lane += w + 14;
    return { ...l, width: w, back: true, at: [(x0 + x1) / 2, low],
      path: `M${x0} ${y0}a${r} ${r} 0 0 1 ${r} ${r}V${low - r}a${r} ${r} 0 0 1 ${-r} ${r}H${x1}a${r} ${r} 0 0 1 ${-r} ${-r}V${y1 + r}a${r} ${r} 0 0 1 ${r} ${-r}` };
  });
  return { nodes: used.map((n) => ({ ...n, x: xOf(n.id), y: y.get(n.id)!, height: high(n.id) })), links: placed,
    width: 2 * margin + (columns.length - 1) * COLUMN + NODE_WIDTH, height: (back.size ? lane : bottom) + 12 };
}
