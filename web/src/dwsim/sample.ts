/** A small flowsheet in the layout DWSIM saves, written by hand for the tests. */
interface Obj { id: string; type: string; tag: string; x?: number; y?: number; in?: (string | null)[]; out?: (string | null)[]; fields?: string }

const connector = (end: "From" | "To", id: string | null) => id
  ? `<Connector IsAttached="true" Attached${end}ObjID="${id}" Attached${end}ConnIndex="0" />` : `<Connector IsAttached="false" />`;
export const stream = (T: number, P: number, F: number, x: Record<string, number>, more = "") => `${more}<Phases>
  <Phase><ID>0</ID><Compounds>${Object.entries(x).map(([n, v]) => `<Compound><Name>${n}</Name><MoleFraction>${v}</MoleFraction></Compound>`).join("")}</Compounds>
  <Properties><temperature>${T}</temperature><pressure>${P}</pressure><molarflow>${F}</molarflow></Properties></Phase>
  <Phase><ID>2</ID><Properties><molarfraction>1</molarfraction></Properties></Phase></Phases>`;

export function dwxml(objects: Obj[], { method = "PengRobinson", more = "", compounds = [["Methane", "74-82-8"], ["Water", "7732-18-5"]] as [string, string][], extra = "" } = {}): string {
  return `<?xml version="1.0" encoding="utf-8"?>
<DWSIM_Simulation_Data>
  <SimulationObjects>${objects.map((o) => `<SimulationObject><Type>DWSIM.UnitOperations.UnitOperations.${o.type}</Type><Name>${o.id}</Name>${o.fields ?? ""}</SimulationObject>`).join("")}</SimulationObjects>
  <GraphicObjects>${objects.map((o) => `<GraphicObject><Name>${o.id}</Name><Tag>${o.tag}</Tag><X>${o.x ?? 0}</X><Y>${o.y ?? 0}</Y>
    <InputConnectors>${(o.in ?? []).map((i) => connector("From", i)).join("")}</InputConnectors>
    <OutputConnectors>${(o.out ?? []).map((i) => connector("To", i)).join("")}</OutputConnectors></GraphicObject>`).join("")}</GraphicObjects>
  <PropertyPackages><PropertyPackage><ID>PP</ID><Type>DWSIM.Thermodynamics.PropertyPackages.${method}PropertyPackage</Type></PropertyPackage>${more}</PropertyPackages>
  <Compounds>${compounds.map(([n, cas]) => `<Compound><Name>${n}</Name><CAS_Number>${cas}</CAS_Number><Molar_Weight>40</Molar_Weight><Critical_Temperature>500</Critical_Temperature><Critical_Pressure>4000000</Critical_Pressure><Critical_Volume>0.2</Critical_Volume><Acentric_Factor>0.1</Acentric_Factor></Compound>`).join("")}</Compounds>
  ${extra}
</DWSIM_Simulation_Data>`;
}

export const bytes = (xml: string) => new TextEncoder().encode(xml);

/** Feed and recycle into a mixer, heater, drum; the liquid splits and part of it returns through a recycle block. */
export const LOOP = dwxml([
  { id: "f", type: "MaterialStream", tag: "FEED", x: 0, y: 100, in: [null], out: ["m"], fields: stream(300, 2e5, 10, { Methane: 0.4, Water: 0.6 }) },
  { id: "r2", type: "MaterialStream", tag: "Return", x: 0, y: 200, in: ["rec"], out: ["m"], fields: stream(320, 2e5, 2, { Water: 1 }) },
  { id: "m", type: "Mixer", tag: "MIX-1", x: 100, y: 100, in: ["f", "r2"], out: ["s1"], fields: "<PressureCalculation>Minimum</PressureCalculation>" },
  { id: "s1", type: "MaterialStream", tag: "S1", x: 150, y: 100, in: ["m"], out: ["h"], fields: stream(302, 2e5, 12, { Methane: 0.33, Water: 0.67 }) },
  { id: "e", type: "EnergyStream", tag: "Q", x: 150, y: 200, out: ["h"] },
  { id: "h", type: "Cooler", tag: "HT-1", x: 200, y: 100, in: ["s1", "e"], out: ["s2"], fields: "<CalcMode>HeatRemoved</CalcMode><DeltaQ>50</DeltaQ><Eficiencia>90</Eficiencia>" },
  { id: "s2", type: "MaterialStream", tag: "S2", x: 250, y: 100, in: ["h"], out: ["v"], fields: stream(320, 2e5, 12, { Methane: 0.33, Water: 0.67 }) },
  { id: "v", type: "Vessel", tag: "V-1", x: 300, y: 100, in: [null, null, null, null, "s2"], out: ["g", "l"], fields: "<OverrideT>true</OverrideT><FlashTemperature>310</FlashTemperature><OverrideP>false</OverrideP>" },
  { id: "g", type: "MaterialStream", tag: "GAS", x: 400, y: 0, in: ["v"], out: [null], fields: stream(310, 2e5, 4, { Methane: 1 }) },
  { id: "l", type: "MaterialStream", tag: "LIQ", x: 350, y: 200, in: ["v"], out: ["sp"], fields: stream(310, 2e5, 8, { Water: 1 }) },
  { id: "sp", type: "Splitter", tag: "SP-1", x: 400, y: 200, in: ["l"], out: ["w", "r1"], fields: "<OperationMode>SplitRatios</OperationMode><SplitRatios><SplitRatio>0.75</SplitRatio><SplitRatio>0.25</SplitRatio><SplitRatio>0</SplitRatio></SplitRatios>" },
  { id: "w", type: "MaterialStream", tag: "WATER", x: 500, y: 200, in: ["sp"], out: [null], fields: stream(310, 2e5, 6, { Water: 1 }) },
  { id: "r1", type: "MaterialStream", tag: "Back", x: 300, y: 300, in: ["sp"], out: ["rec"], fields: stream(310, 2e5, 2, { Water: 1 }) },
  { id: "rec", type: "Recycle", tag: "REC-1", x: 200, y: 300, in: ["r1"], out: ["r2"] },
  { id: "a", type: "Adjust", tag: "ADJ-1", x: 500, y: 300 },
]);
