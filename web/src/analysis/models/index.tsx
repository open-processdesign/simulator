import { DOUBLE_PIPE, PHASE_CHANGE, REBOILER } from "./heat";
import { METHANE_HYDRATE, POLYMER_SOLUTION } from "./equilibrium";
import { PROPERTY_FIT } from "./properties";
import { NETWORK_FIT, POLYMERIZATION } from "./reactors";
import { FLOW_METER, PIPE_TRANSIENT, PRESSURE_NETWORK, STEAM_EJECTOR } from "./hydraulics";
import { BATCH_CYCLE, BATCH_RECTIFIER } from "./batch";
import { FILTER_CYCLE } from "./solids";
import { ADSORPTION_MIXTURE } from "./adsorption";
import { ECONOMIC_RISK, EQUIPMENT_PRICE, OPERATING_COST } from "./economics";
import { BLOWDOWN, FLARE_HEADER, RELIEF_FLOW, RELIEF_RATING, RUPTURE_DISK } from "./safety";
import { AMINE_SWEETENING, GAS_HYDRATE, GLYCOL_DRYING, SOLID_FLASH, SOUR_WATER } from "./gas";
import { ELECTROLYTE_FIT, ELECTROLYTE_FLASH } from "./electrolytes";
import { ModelTool } from "./ModelTool";
import type { ModelDef } from "./types";

const tool = (def: ModelDef) => function Tool() { return <ModelTool def={def} />; };

/** Calculators drawn from their definitions, by the group of the Analysis page they belong to. */
export const DEFINITIONS: Record<string, ModelDef[]> = {
  mixture: [PROPERTY_FIT, POLYMER_SOLUTION, METHANE_HYDRATE, GAS_HYDRATE, AMINE_SWEETENING, SOUR_WATER, GLYCOL_DRYING, SOLID_FLASH, ELECTROLYTE_FLASH, ELECTROLYTE_FIT],
  equipment: [DOUBLE_PIPE, PHASE_CHANGE, REBOILER, PRESSURE_NETWORK, PIPE_TRANSIENT, FLOW_METER, STEAM_EJECTOR, ADSORPTION_MIXTURE],
  reactors: [NETWORK_FIT, POLYMERIZATION],
  solids: [FILTER_CYCLE],
  batch: [BATCH_RECTIFIER, BATCH_CYCLE],
  safety: [RELIEF_FLOW, RELIEF_RATING, RUPTURE_DISK, FLARE_HEADER, BLOWDOWN],
  costs: [EQUIPMENT_PRICE, OPERATING_COST, ECONOMIC_RISK],
};
export const MODELS: Record<string, Record<string, () => React.JSX.Element>> = Object.fromEntries(
  Object.entries(DEFINITIONS).map(([group, defs]) => [group, Object.fromEntries(defs.map((def) => [def.tool, tool(def)]))]),
);
