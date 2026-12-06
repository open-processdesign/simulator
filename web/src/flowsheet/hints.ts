/**
 * Unit input hints (T100): which inputs define each unit, typical values and common
 * mistakes. The text lives in `web/locales` under `hints.units.<type>`; this file only
 * says which textbooks each hint draws on. Hints never fill in values (ROADMAP: the
 * engine computes, guidance only suggests inputs).
 */
export type HintSource = "turton" | "seider" | "towler" | "fogler" | "felder" | "wankat";

export const HINT_SOURCES: Record<string, HintSource[]> = {
  feed: ["felder"],
  product: [],
  mixer: ["felder"],
  splitter: ["felder"],
  flash: ["seider", "wankat"],
  heater: ["turton"],
  heat_exchanger: ["turton", "towler"],
  valve: ["seider"],
  pump: ["turton"],
  compressor: ["turton", "towler"],
  expander: ["towler"],
  polytropic_compressor: ["turton", "towler"],
  multistage_compressor: ["turton", "towler"],
  pipe: ["seider"],
  conversion_reactor: ["felder"],
  equilibrium_reactor: ["seider", "fogler"],
  cstr: ["fogler"],
  pfr: ["fogler"],
  shortcut_column: ["turton", "wankat"],
  distillation_column: ["seider", "wankat"],
};
