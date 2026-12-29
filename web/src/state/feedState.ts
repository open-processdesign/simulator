import type { Flowsheet, StreamState, Unit } from "@/opd/types";

export function detachedFeedState(unit: Unit): StreamState | undefined {
  return unit.type === "feed" ? unit.options?.feed_state as StreamState | undefined : undefined;
}

export function withDetachedFeedState(unit: Unit, state: StreamState | undefined): Unit {
  if (unit.type !== "feed" || (!state && !detachedFeedState(unit))) return unit;
  const { options: { feed_state: _state, ...options } = {}, ...rest } = unit;
  if (state) options.feed_state = state;
  return Object.keys(options).length ? { ...rest, options } : rest;
}

export function feedState(doc: Flowsheet, unit: Unit): StreamState | undefined {
  const stream = doc.streams.find((s) => s.from.unit === unit.id);
  return stream ? stream.state : detachedFeedState(unit);
}

export function filterFeedComponents(state: StreamState | undefined, keep: (id: string) => boolean) {
  if (!state?.mole_fractions) return state;
  const entries = Object.entries(state.mole_fractions);
  const kept = entries.filter(([id]) => keep(id));
  return entries.length === kept.length ? state : { ...state, mole_fractions: Object.fromEntries(kept) };
}
