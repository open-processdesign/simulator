/**
 * Unit input hints (T100): which inputs define each unit, typical values and common
 * mistakes. The text lives in `web/locales` under `hints.units.<type>`; this file only
 * says which textbooks each hint draws on. Hints never fill in values (ROADMAP: the
 * engine computes, guidance only suggests inputs).
 */
import { MODEL_SOURCES } from "./models";

export type HintSource = "turton" | "seider" | "towler" | "fogler" | "felder" | "wankat" | "coulson" | "epa" | "nptel" | "geankoplis" | "ruthven";

export const HINT_SOURCES: Record<string, HintSource[]> = {
  feed: ["felder"],
  product: [],
  mixer: ["felder"],
  splitter: ["felder"],
  flash: ["seider", "wankat"],
  decanter: ["seider", "wankat"],
  three_phase_flash: ["seider", "wankat"],
  component_splitter: ["seider"],
  filter: ["seider"],
  absorber: ["wankat"],
  stripper: ["wankat"],
  liquid_liquid_extractor: ["wankat"],
  heater: ["turton"],
  air_cooler: ["towler"],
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
  yield_reactor: ["seider"],
  gibbs_reactor: ["seider"],
  cstr: ["fogler"],
  pfr: ["fogler"],
  shortcut_column: ["turton", "wankat"],
  distillation_column: ["seider", "wankat"],
  ...MODEL_SOURCES,
};
