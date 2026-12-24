import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid, useShow } from "./CostTools";
import { EditTable, uniqueNames, type TableColumn, type TableRow } from "./EditTable";
import { FieldHeading, useNumbers } from "./fields";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const BAR = 1e5, MW = 1e6, KWH = 3.6e6, CONDENSER = "condenser";
type Header = TableRow & { pressure: number; temperature: number | null };
type Flow = { /** Empty: closes the balance of the header it feeds. */ flow: number | null; max: number | null };
type Boiler = TableRow & Flow & { header: string; efficiency: number };
type User = TableRow & { header: string; duty: number; condensate: number; returned: number };
type Turbine = TableRow & Flow & { from: string; to: string; efficiency: number };
type Letdown = TableRow & Flow & { from: string; to: string };

type Equipment = { kind: "boilers" | "users" | "turbines" | "letdowns"; flow: number; power?: number; duty?: number; fuel_energy?: number };
type Answer = { equipment: Record<string, Equipment>; headers: Record<string, { pressure: number; temperature: number }>; deaerator: { steam_flow: number };
  totals: Record<"power" | "fuel_energy" | "makeup_flow" | "spray_flow", number>; active_limits?: Record<string, string[]>; operating_cost?: number; bought_power?: number; sold_power?: number };

/** Steam headers with boilers, turbines, let-down valves and users: balance or cheapest operation (T254, T255). */
export function SteamTool() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const balance = useCalculation("steam_network"), cheapest = useCalculation("optimise_steam_network");
  const [mode, setMode] = useState<"balance" | "cost">("balance");
  const { outcome, run, ready } = mode === "balance" ? balance : cheapest;
  const [headers, setHeaders] = useState<Header[]>([{ name: "HP", pressure: 40 * BAR, temperature: 673 }, { name: "LP", pressure: 5 * BAR, temperature: 433 }]);
  const [boilers, setBoilers] = useState<Boiler[]>([{ name: "B1", header: "HP", efficiency: 0.88, flow: null, max: 8 }]);
  const [users, setUsers] = useState<User[]>([{ name: "U1", header: "HP", duty: 2 * MW, condensate: 453, returned: 0.8 }, { name: "U2", header: "LP", duty: 8 * MW, condensate: 403, returned: 0.8 }]);
  const [turbines, setTurbines] = useState<Turbine[]>([{ name: "T1", from: "HP", to: "LP", efficiency: 0.75, flow: 2.5, max: 3 }]);
  const [letdowns, setLetdowns] = useState<Letdown[]>([{ name: "V1", from: "HP", to: "LP", flow: null, max: null }]);
  const { values: f, field } = useNumbers("steam", { feedwater_temperature: 393.15, makeup_temperature: 293.15, spray_temperature: 378.15, blowdown: 0.02, heating_value: 50, mechanical_efficiency: 0.95, condenser_pressure: 0.1 * BAR,
    fuel: 10e-9, electricity: 0.1, sold: 0.06, water: 0.002, power_demand: 1.5 * MW });
  const name = (key: string, options: Record<string, unknown> = {}) => t(`analysis.steam.${key}`, options);
  // Renaming a header keeps the equipment on it.
  const editHeaders = (next: Header[]) => {
    const moved = next.length === headers.length ? (id: string) => next[headers.findIndex((h) => h.name === id)]?.name ?? id : (id: string) => id;
    setHeaders(next);
    setBoilers(boilers.map((b) => ({ ...b, header: moved(b.header) })));
    setUsers(users.map((u) => ({ ...u, header: moved(u.header) })));
    setTurbines(turbines.map((e) => ({ ...e, from: moved(e.from), to: moved(e.to) })));
    setLetdowns(letdowns.map((e) => ({ ...e, from: moved(e.from), to: moved(e.to) })));
  };
  const options = headers.map((h) => ({ value: h.name, label: h.name }));
  const at = (key: string) => ({ key, label: name("header"), options }), from = { key: "from", label: name("from"), options };
  const to = { key: "to", label: name("to"), options };
  const flow = mode === "balance" ? { key: "flow", label: name("flow"), kind: "mass_flow", optional: true } : { key: "max", label: name("max"), kind: "mass_flow", optional: true };
  const known = new Set(headers.map((h) => h.name));
  const feeding = (id: string) => [...boilers.filter((b) => b.header === id && b.flow === null), ...letdowns.filter((v) => v.to === id && v.flow === null)];
  const problem = () => {
    if (!uniqueNames([...headers, ...boilers, ...users, ...turbines, ...letdowns])) return name("names");
    if ([...boilers, ...users].some((e) => !known.has(e.header)) || [...turbines, ...letdowns].some((e) => !known.has(e.from) || (!known.has(e.to) && !("efficiency" in e && e.to === CONDENSER)) || e.from === e.to)) return name("places");
    if (mode === "cost") return undefined;
    const open = headers.find((h) => feeding(h.name).length !== 1);
    if (open) return name(feeding(open.name).length ? "two_balances" : "no_balance", { header: open.name });
    return turbines.some((e) => e.flow === null) ? name("turbine_flow") : undefined;
  };
  const amount = (e: Flow) => (mode === "balance" ? (e.flow === null ? {} : { flow: e.flow }) : e.max === null ? {} : { max_flow: e.max });
  const lowest = headers.reduce((a, b) => (b.pressure < a.pressure ? b : a), headers[0]);
  const request = () => ({
    headers: headers.map((h) => ({ id: h.name, pressure: h.pressure, ...(h.temperature === null ? {} : { temperature: h.temperature }), ...(mode === "balance" ? { balance: feeding(h.name)[0].name } : {}) })),
    boilers: boilers.map((b) => ({ id: b.name, header: b.header, efficiency: b.efficiency, heating_value: f.heating_value * 1e6, blowdown_share: f.blowdown, ...amount(b) })),
    users: users.map((u) => ({ id: u.name, header: u.header, duty: u.duty, condensate_temperature: u.condensate, return_share: u.returned })),
    turbines: turbines.map((e) => ({ id: e.name, from_header: e.from, isentropic_efficiency: e.efficiency, mechanical_efficiency: f.mechanical_efficiency,
      ...(e.to === CONDENSER ? { condenser_pressure: f.condenser_pressure, condenser_return_share: 1 } : { to_header: e.to, spray_temperature: f.spray_temperature }), ...amount(e) })),
    letdowns: letdowns.map((e) => ({ id: e.name, from_header: e.from, to_header: e.to, spray_temperature: f.spray_temperature, ...amount(e) })),
    deaerator: { pressure: lowest.pressure, temperature: f.feedwater_temperature, makeup_temperature: f.makeup_temperature, steam_header: lowest.name },
    ...(mode === "cost" ? { prices: { fuel: f.fuel, water: f.water, buy_power: f.electricity / KWH, sell_power: f.sold / KWH }, power_demand: f.power_demand } : {}),
  });
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={problem()} onRun={() => void run(null, request())}
      inputs={<>
        <Choice label={name("mode")} value={mode} onChange={(v) => setMode(v as "balance")} options={["balance", "cost"].map((value) => ({ value, label: name(`modes.${value}`) }))} />
        <FieldHeading>{name("headers")}</FieldHeading>
        <EditTable first={name("name")} rows={headers} onChange={editHeaders} blank={(n) => ({ name: `H${n}`, pressure: 10 * BAR, temperature: null })}
          columns={[{ key: "pressure", label: `${name("pressure")} [bar]`, scale: BAR }, { key: "temperature", label: name("temperature"), kind: "temperature", optional: true }]} />
        <p className="text-xs text-subtle">{name("header_help")}</p>
        <FieldHeading>{name("kinds.boilers")}</FieldHeading>
        <EditTable first={name("name")} rows={boilers} onChange={setBoilers} blank={(n) => ({ name: `B${n}`, header: headers[0].name, efficiency: 0.88, flow: 1, max: null })}
          columns={[at("header"), { key: "efficiency", label: "η" }, flow] as TableColumn<Boiler>[]} />
        <FieldHeading>{name("kinds.turbines")}</FieldHeading>
        <EditTable first={name("name")} rows={turbines} least={0} onChange={setTurbines} blank={(n) => ({ name: `T${n}`, from: headers[0].name, to: CONDENSER, efficiency: 0.75, flow: 1, max: null })}
          columns={[from, { ...to, options: [...options, { value: CONDENSER, label: name("condenser") }] }, { key: "efficiency", label: "η" }, flow] as TableColumn<Turbine>[]} />
        <FieldHeading>{name("kinds.letdowns")}</FieldHeading>
        <EditTable first={name("name")} rows={letdowns} least={0} onChange={setLetdowns} blank={(n) => ({ name: `V${n}`, from: headers[0].name, to: lowest.name, flow: null, max: null })}
          columns={[from, to, flow] as TableColumn<Letdown>[]} />
        <p className="text-xs text-subtle">{name(mode === "balance" ? "flow_help" : "max_help")}</p>
        <FieldHeading>{name("kinds.users")}</FieldHeading>
        <EditTable first={name("name")} rows={users} onChange={setUsers} blank={(n) => ({ name: `U${n}`, header: lowest.name, duty: MW, condensate: 403, returned: 0.8 })}
          columns={[at("header"), { key: "duty", label: `${name("duty")} [MW]`, scale: MW }, { key: "condensate", label: name("condensate"), kind: "temperature" }, { key: "returned", label: name("returned") }] as TableColumn<User>[]} />
        <FieldHeading>{name("water_side")}</FieldHeading>
        {field("feedwater_temperature", "temperature")}{field("makeup_temperature", "temperature")}{field("spray_temperature", "temperature")}{field("blowdown", "fraction", (v) => v >= 0 && v < 1)}
        {field("heating_value", "number")}{field("mechanical_efficiency", "fraction", (v) => v > 0 && v <= 1)}{turbines.some((e) => e.to === CONDENSER) && field("condenser_pressure", "pressure")}
        {mode === "cost" && <>
          <FieldHeading>{name("prices")}</FieldHeading>
          {field("fuel", "energy_price", (v) => v >= 0)}{field("electricity", "number", (v) => v >= 0)}{field("sold", "number", (v) => v >= 0)}{field("water", "number", (v) => v >= 0)}{field("power_demand", "power", (v) => v >= 0)}
        </>}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Answer;
        const energy = (e: Equipment) => e.power ?? e.duty ?? e.fuel_energy;
        const limit = (id: string) => (r.active_limits?.[id]?.length ? name("at_limit") : "");
        return (
          <>
            <KeyFigures items={[...(r.operating_cost === undefined ? [] : [{ label: name("cost_per_hour"), kind: "money", value: r.operating_cost * 3600 }]),
              { label: name("fuel_energy"), kind: "power", value: r.totals.fuel_energy }, { label: name("power"), kind: "power", value: r.totals.power },
              { label: name("fresh_water"), kind: "mass_flow", value: r.totals.makeup_flow + r.totals.spray_flow },
              ...(r.bought_power === undefined ? [] : [{ label: name("bought"), kind: "power", value: r.bought_power }, { label: name("sold_power"), kind: "power", value: r.sold_power! }])]} />
            <Card title={name("equipment")}>
              <Grid headers={[name("name"), name("kind"), `${name("steam_flow")} [${units.unit("mass_flow")}]`, `${name("energy")} [${units.unit("power")}]`, ...(r.active_limits ? [name("limit")] : [])]}
                rows={[...Object.entries(r.equipment).map(([id, e]) => ({ key: id, cells: [id, name(`energies.${e.kind}`), show("mass_flow", e.flow), show("power", energy(e)), ...(r.active_limits ? [limit(id)] : [])] })),
                  { key: "deaerator", cells: [name("deaerator"), name("deaerator_kind"), show("mass_flow", r.deaerator.steam_flow), "–", ...(r.active_limits ? [""] : [])] }]} />
            </Card>
            <Card title={name("headers")}>
              <Grid headers={[name("name"), `${name("pressure")} [${units.unit("pressure")}]`, `${name("temperature")} [${units.unit("temperature")}]`]}
                rows={Object.entries(r.headers).map(([id, h]) => ({ key: id, cells: [id, show("pressure", h.pressure), show("temperature", h.temperature)] }))} />
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
