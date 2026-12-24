import { expect, it } from "vitest";
import { unitDef } from "@/flowsheet/catalog";
import { bytes, dwxml, LOOP, stream } from "./sample";
import { readDwsim } from "./read";

const read = (xml: string) => readDwsim(bytes(xml), "Case.dwxml");
const gas = { Methane: 0.5, Water: 0.5 };
/** One unit between a feed and its products. */
const single = (type: string, fields: string, outs = 1, options: Parameters<typeof dwxml>[1] = {}) => read(dwxml([
  { id: "f", type: "MaterialStream", tag: "IN", in: [null], out: ["u"], fields: stream(400, 2e5, 10, gas) },
  { id: "u", type, tag: "U-1", x: 100, in: ["f"], out: ["p0", "p1", "p2"].slice(0, outs), fields },
  ...["p0", "p1", "p2"].slice(0, outs).map((id, i) => ({ id, type: "MaterialStream", tag: `OUT${i}`, x: 200, y: 100 * i, in: ["u"], out: [null], fields: stream(350, 1e5, i ? 6 : 4, i ? { Methane: 0.1, Water: 0.9 } : { Methane: 0.9, Water: 0.1 }) })),
], options));

it("reads components, method, streams and settings, and closes the recycle", async () => {
  const { doc, notes, energyStreams } = await read(LOOP);
  expect(doc.name).toBe("Case");
  expect(doc.components.map((c) => c.cas)).toEqual(["74-82-8", "7732-18-5"]);
  expect(doc.thermo.package).toBe("PR");
  const unit = (id: string) => doc.units.find((u) => u.id === id)!;
  // 50 kW removed, of which 90 % leave the stream.
  expect(unit("HT-1").specs).toEqual({ duty: { value: -45000, unit: "W" } });
  expect(unit("V-1").specs).toEqual({ temperature: { value: 310, unit: "K" }, pressure_drop: { value: 0, unit: "Pa" } });
  expect(unit("SP-1").specs).toEqual({ split_out1: { value: 0.75, unit: "1" } });
  const ends = Object.fromEntries(doc.streams.map((s) => [s.id, [s.from, s.to].map((e) => `${e.unit}.${e.port}`)]));
  expect(ends.Back).toEqual(["SP-1.out2", "MIX-1.in2"]);
  expect(ends.Return).toBeUndefined();
  expect(ends.GAS[0]).toBe("V-1.vapor");
  expect(ends.LIQ).toEqual(["V-1.liquid", "SP-1.in"]);
  const feed = doc.streams.find((s) => s.id === "FEED")!;
  expect(feed.state).toEqual({ temperature: { value: 300, unit: "K" }, pressure: { value: 2e5, unit: "Pa" }, molar_flow: { value: 10, unit: "mol/s" }, mole_fractions: { [doc.components[0].id]: 0.4, [doc.components[1].id]: 0.6 } });
  expect(doc.streams.filter((s) => s.state)).toHaveLength(1);
  expect(notes.map((n) => n.code)).toEqual(["heater_efficiency", "logical"]);
  expect(energyStreams).toBe(1);
  // No two symbols on top of each other, and every port exists.
  const at = Object.values(doc.layout!);
  expect(at).toHaveLength(doc.units.length);
  expect(new Set(at.map((p) => `${p.x},${p.y}`)).size).toBe(at.length);
  for (const s of doc.streams) {
    expect(unitDef(doc.units.find((u) => u.id === s.from.unit)!.type)!.outlets).toContain(s.from.port);
    expect(unitDef(doc.units.find((u) => u.id === s.to.unit)!.type)!.inlets).toContain(s.to.port);
  }
});

it("turns per cent, kilowatts and inches into SI units", async () => {
  const pump = await single("Pump", "<CalcMode>Delta_P</CalcMode><DeltaP>300000</DeltaP><Eficiencia>70</Eficiencia>");
  expect(pump.doc.units[0].specs).toEqual({ pressure_increase: { value: 3e5, unit: "Pa" }, efficiency: { value: 0.7, unit: "1" } });
  const heater = await single("Heater", "<CalcMode>OutletTemperature</CalcMode><OutletTemperature>420</OutletTemperature><DeltaP>1000</DeltaP>");
  expect(heater.doc.units[0].specs).toEqual({ temperature: { value: 420, unit: "K" }, pressure_drop: { value: 1000, unit: "Pa" } });
  const pipe = await single("Pipe", "<Profile><Sections><Section><Comprimento>50</Comprimento><Elevacao>3</Elevacao><Quantidade>2</Quantidade><DI>2</DI></Section></Sections></Profile>");
  expect(pipe.doc.units[0].specs).toMatchObject({ pipe_length: { value: 100 }, pipe_diameter: { value: 0.0508 }, pipe_elevation: { value: 6 } });
});

it("keeps what a unit without a counterpart made as feeds", async () => {
  const { doc, notes } = await single("DistillationColumn", "", 2);
  expect(notes).toEqual([{ code: "replaced", tag: "U-1", what: "DistillationColumn" }]);
  expect(doc.units.map((u) => u.type).sort()).toEqual(["feed", "feed", "feed", "product", "product", "product"]);
  expect(doc.streams.find((s) => s.id === "OUT1")!.state!.molar_flow!.value).toBe(6);
});

it("counts a specification in per cent only when it is one", async () => {
  // DWSIM leaves "%" beside a flow; 1.5 is then mol/s, and its solved streams tell the split.
  const spec = (kind: string) => `<SpecifiedStreamIndex>0</SpecifiedStreamIndex><SeparationSpecs><SeparationSpec CompID="Methane" SepSpec="${kind}" SpecUnit="%" SpecValue="80" /></SeparationSpecs>`;
  const share = async (kind: string) => {
    const { doc } = await single("ComponentSeparator", spec(kind), 2);
    return (doc.units[0].options!.recoveries as Record<string, number>)[doc.components[0].id];
  };
  expect(await share("PercentInletMolarFlow")).toBe(0.8);
  expect(await share("MolarFlow")).toBeCloseTo(4 * 0.9 / 5, 10);
});

it("parts the two outlets of a reactor and converts its reactions", async () => {
  const reaction = (type: string, fields: string) => `<Reactions><Reaction><ID>r</ID><Name>R</Name><ReactionType>${type}</ReactionType><ReactionPhase>Vapor</ReactionPhase><ReactionBasis>MolarConc</ReactionBasis><BaseReactant>Methane</BaseReactant>${fields}
    <Compounds><Compound Name="Methane" StoichCoeff="-2" DirectOrder="1" ReverseOrder="0" /><Compound Name="Water" StoichCoeff="1" DirectOrder="0" ReverseOrder="1" /></Compounds></Reaction></Reactions>
    <ReactionSets><ReactionSet><ID>DefaultSet</ID><Reactions><Reaction ReactionID="r" Rank="0" IsActive="true" /></Reactions></ReactionSet></ReactionSets>`;
  const mode = "<ReactorOperationMode>Adiabatic</ReactorOperationMode><ReactionSetID>DefaultSet</ReactionSetID>";
  const conversion = (await single("Reactor_Conversion", mode, 2, { extra: reaction("Conversion", "<Expression>67</Expression>") })).doc;
  const [methane, water] = conversion.components.map((c) => c.id);
  expect(conversion.units.slice(0, 2).map((u) => u.type)).toEqual(["conversion_reactor", "flash"]);
  expect(conversion.units[0].options!.reactions).toEqual([{ stoichiometry: { [methane]: -2, [water]: 1 }, key: methane, conversion: 0.67 }]);
  // r = 3 C mol/(L s) with C in kmol/m³ is 3 s⁻¹ per base reactant, 1.5 s⁻¹ per extent.
  const kinetic = (await single("Reactor_PFR", mode + "<Volume>2</Volume>", 1, { extra: reaction("Kinetic", "<ConcUnit>kmol/m3</ConcUnit><VelUnit>mol/[L.s]</VelUnit><A_Forward>3</A_Forward><E_Forward>50000</E_Forward><A_Reverse>0</A_Reverse>") })).doc;
  expect(kinetic.units[0].options!.reactions).toEqual([{ stoichiometry: { [methane]: -2, [water]: 1 }, k0: 1.5, Ea: 50000, orders: { [methane]: 1 } }]);
});

it("takes unknown components with the constants of the file and names a method that is missing", async () => {
  const { doc, notes } = await single("Valve", "<CalcMode>OutletPressure</CalcMode><OutletPressure>100000</OutletPressure>", 1, { method: "CoolProp", compounds: [["Methane", "74-82-8"], ["Water", ""]] });
  expect(doc.components[1]).toMatchObject({ name: "Water", user: { molar_mass_kg_mol: 0.04, critical_temperature_K: 500, critical_volume_m3_mol: 0.0002 } });
  expect(notes).toEqual([{ code: "own_component", what: "Water" }, { code: "method", what: "CoolProp", to: "PR" }]);
});

it("leads more than three streams through further mixers", async () => {
  const names = ["a", "b", "c", "d", "e"];
  const { doc } = await read(dwxml([
    ...names.map((id, i) => ({ id, type: "MaterialStream", tag: id.toUpperCase(), y: 100 * i, in: [null], out: ["m"], fields: stream(300, 2e5, 1, { Water: 1 }) })),
    { id: "m", type: "Mixer", tag: "M", x: 200, in: names, out: ["o"] },
    { id: "o", type: "MaterialStream", tag: "O", x: 300, in: ["m"], out: [null], fields: stream(300, 2e5, 5, { Water: 1 }) },
  ]));
  expect(doc.units.filter((u) => u.type === "mixer")).toHaveLength(2);
  const targets = doc.streams.filter((s) => s.to.port !== "in").map((s) => `${s.to.unit}.${s.to.port}`);
  expect(new Set(targets).size).toBe(6);
});

it("refuses other files", async () => {
  await expect(read("<html/>")).rejects.toThrow();
  await expect(read("no xml")).rejects.toThrow();
});
