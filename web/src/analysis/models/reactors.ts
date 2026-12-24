import type { ModelDef } from "./types";

const service = (name: string) => (form: Record<string, unknown>) => form.service === name;
const RADICAL = service("radical"), STEP = service("step");

export const POLYMERIZATION: ModelDef = {
  tool: "polymerization",
  fields: [
    { key: "service", options: ["radical", "step"], start: "radical" },
    { key: "monomer", options: ["styrene", "methyl_methacrylate", "vinyl_acetate", "methyl_acrylate", "butyl_acrylate", "acrylonitrile", "own"], start: "styrene", when: RADICAL },
    { key: "propagation_factor", kind: "rate_factor", start: 42660, when: (f) => RADICAL(f) && f.monomer === "own" },
    { key: "propagation_energy", kind: "molar_energy", start: 32500, when: (f) => RADICAL(f) && f.monomer === "own" },
    { key: "molar_mass", kind: "molar_mass", start: 0.104, when: (f) => STEP(f) || f.monomer === "own" },
    { key: "temperature", kind: "temperature", start: 333.15, when: RADICAL },
    { key: "time", kind: "time", start: 3600 },
    { key: "monomer_concentration", kind: "molar_density", start: 8350, when: RADICAL },
    { key: "initiator_concentration", kind: "molar_density", start: 20, when: RADICAL },
    { heading: "rate_constants", when: RADICAL },
    { key: "decomposition_rate", kind: "rate_factor", start: 1e-5, when: RADICAL },
    { key: "efficiency", kind: "fraction", start: 0.6, when: RADICAL },
    { key: "termination_rate", kind: "rate_factor", start: 30000, when: RADICAL },
    { key: "disproportionation", kind: "fraction", start: 0, when: RADICAL },
    { key: "transfer_monomer", kind: "rate_factor", start: 0, when: RADICAL },
    { key: "transfer_agent", kind: "rate_factor", start: 0, when: RADICAL },
    { key: "agent_concentration", kind: "molar_density", start: 0, when: RADICAL },
    { key: "rate", kind: "rate_factor", start: 1e-5, when: STEP },
    { key: "group_concentration", kind: "molar_density", start: 5000, when: STEP },
  ],
  figures: [["conversion", "fraction", 3], ["number_average_mass", "molar_mass", 1], ["weight_average_mass", "molar_mass", 1], ["dispersity", "number", 3], ["number_length", "number", 0], ["weight_length", "number", 0],
    ["polymer_mass", "density", 1], ["propagation_rate", "rate_factor", 4], ["radical_concentration", "rate_factor", 8], ["initiator_left", "fraction", 3]],
  charts: [{ key: "distribution", x: "chain_log_mass", xKind: "number", y: ["distribution"], yKind: "number", from: 0 }, { key: "conversion_curve", x: "time", xKind: "time", y: ["conversion_curve"], yKind: "fraction", from: 0 }],
};

const REACTIONS = `pinene -> dipentene ; k = 1e-4
pinene -> alloocimene ; k = 1e-4
alloocimene -> pyronene ; k = 1e-4
alloocimene -> dimer ; k = 1e-4
dimer -> alloocimene ; k = 1e-4`;
// Thermal isomerization of α-pinene (Fuguitt and Hawkins, 1947; Box et al., 1973), as in the COPS problem set.
const DATA = `T t pinene dipentene alloocimene pyronene dimer
462.65 0 100 0 0 0 0
462.65 1230 88.35 7.3 2.3 0.4 1.75
462.65 3060 76.4 15.6 4.5 0.7 2.8
462.65 4920 65.1 23.1 5.3 1.1 5.8
462.65 7800 50.4 32.9 6.0 1.5 9.3
462.65 10680 37.5 42.7 6.0 1.9 12.0
462.65 15030 25.9 49.1 5.9 2.2 17.0
462.65 22620 14.0 57.4 5.1 2.6 21.0
462.65 36420 4.5 63.1 3.8 2.9 25.7`;

export const NETWORK_FIT: ModelDef = {
  tool: "network_fit",
  fields: [
    { key: "reactions", text: 6, start: REACTIONS },
    { key: "data", text: 11, start: DATA },
    { key: "weighting", options: ["absolute", "relative"], start: "absolute" },
    { key: "reference_temperature", kind: "temperature" },
  ],
  figures: [["constants", "number", 0], ["points", "number", 0], ["standard_deviation", "molar_density"], ["sum_of_squares", "number"], ["condition_number", "number", 1], ["reference_temperature", "temperature"]],
};
