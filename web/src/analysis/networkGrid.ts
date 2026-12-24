import type { NetworkMatch } from "@/engine/bootstrap";

/**
 * Order of the exchangers from the hot end to the cold end: along every hot stream by falling and
 * along every cold stream by falling temperature, region by region. Parallel branches stand beside each other.
 */
export function networkOrder(matches: NetworkMatch[]): number[] {
  const before = (a: NetworkMatch, b: NetworkMatch) => a.region !== b.region ? a.region < b.region
    : (a.hot !== null && a.hot === b.hot && a.hot_in > b.hot_in + 1e-6) || (a.cold !== null && a.cold === b.cold && a.cold_out > b.cold_out + 1e-6);
  const left = matches.map((_, k) => k), order: number[] = [];
  while (left.length) {
    // Two streams can ask for opposite orders; then the hottest exchanger goes first.
    const free = left.filter((k) => !left.some((j) => j !== k && before(matches[j], matches[k])));
    const next = (free.length ? free : left).reduce((a, b) => (Math.max(matches[b].hot_in, matches[b].cold_out) > Math.max(matches[a].hot_in, matches[a].cold_out) ? b : a));
    order.push(next);
    left.splice(left.indexOf(next), 1);
  }
  return order;
}
