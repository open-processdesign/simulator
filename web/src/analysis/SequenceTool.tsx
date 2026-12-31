import { ArrowDown, ArrowUp } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberCell } from "@/components/NumberCell";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { componentByCas } from "@/components-db/search";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import type { Component, Flowsheet, StreamState } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun, type RunResults } from "@/state/RunProvider";
import { compare, improve, stop, useSession } from "@/synthesis/session";
import type { CostSettings } from "@/synthesis/steps";
import { FieldHeading } from "./fields";
import { AzeotropeTool } from "./AzeotropeTool";
import { Improve, SequenceComparison, StepList } from "./SequenceComparison";
import { Choice } from "./shared";

/** As in the engine (synthesis/contract.py): fewer have nothing to compare, more have too many sequences. */
const MIN = 3, MAX = 6;

interface Row { id: string; fraction: number | null; purity: number | null; recovery: number | null }
type Thermal = "temperature" | "vapor_fraction";
interface Inputs {
  /** From light to heavy. */
  rows: Row[]; thermal: Thermal; temperature: number | null; vapor_fraction: number | null; pressure: number | null; molar_flow: number | null;
  /** Empty: the pressure of the feed. */
  column_pressure: number | null; factor: number;
  costs: CostSettings;
}

const boiling = (c: Component) => c.user?.boiling_point_K ?? c.petroleum?.mean_boiling_point_K ?? (c.cas ? componentByCas(c.cas)?.tb : undefined);

/** By normal boiling point; as in the flowsheet if one is not known. */
function lightFirst(components: Component[]): Component[] {
  const known = components.map((c) => ({ c, tb: boiling(c) }));
  return known.some((k) => k.tb === undefined) ? components : known.sort((a, b) => a.tb! - b.tb!).map((k) => k.c);
}

/** Streams that can be the feed: the entered ones, and those of the last run. */
function feedsOf(doc: Flowsheet, results: RunResults | null): Record<string, StreamState> {
  const complete = (s?: StreamState) => !!s?.pressure && !!s.molar_flow && !!(s.temperature || s.vapor_fraction) && !!s.mole_fractions;
  return Object.fromEntries(doc.streams.map((s) => [s.id, results?.streams[s.id] ?? s.state] as const)
    .filter((entry): entry is readonly [string, StreamState] => complete(entry[1])));
}

function fromStream(old: Inputs, s: StreamState): Inputs {
  // A solved stream has both; inside the two-phase region only the vapour fraction with the pressure says where it is.
  const vf = s.vapor_fraction?.value, byFraction = vf !== undefined && (!s.temperature || (vf > 0 && vf < 1));
  return { ...old, thermal: byFraction ? "vapor_fraction" : "temperature", vapor_fraction: byFraction ? vf : null, temperature: byFraction ? null : s.temperature!.value,
    pressure: s.pressure!.value, molar_flow: s.molar_flow!.value, rows: old.rows.map((r) => ({ ...r, fraction: s.mole_fractions?.[r.id] ?? 0 })) };
}

/** Every way to separate a mixture with simple columns, side by side (T1376). */
export function SequenceTool() {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const { client, status } = useEngine();
  const id = useDocuments()?.book.active ?? "";
  const session = useSession(id);
  const feeds = feedsOf(doc, run.state === "done" && !stale ? run.results : null);
  const [source, setSource] = useState(Object.keys(feeds)[0] ?? "");
  const [inputs, setInputs] = useState<Inputs>(() => {
    const blank: Inputs = { rows: lightFirst(doc.components).map((c) => ({ id: c.id, fraction: null, purity: 0.98, recovery: 0.98 })),
      thermal: "vapor_fraction", temperature: null, vapor_fraction: 0, pressure: 101325, molar_flow: null, column_pressure: null, factor: 1.2,
      costs: { operating_hours: 8000, capital_charge: 0.2, relative_uncertainty: 0.1 } };
    return feeds[source] ? fromStream(blank, feeds[source]) : blank;
  });
  const [left, setLeft] = useState<string[]>([]);
  /** Options of the engine that no published example confirms (T1514, T1515). */
  const [second, setSecond] = useState("");
  const [joined, setJoined] = useState<string[]>([]);
  const [heat, setHeat] = useState<"" | "first" | "second">("");
  const [azeotrope, setAzeotrope] = useState(false);
  const name = (key: string, o: Record<string, unknown> = {}) => t(`analysis.sequences.${key}`, o);
  const set = (part: Partial<Inputs>) => { setInputs({ ...inputs, ...part }); };
  const cost = (part: Partial<CostSettings>) => set({ costs: { ...inputs.costs, ...part } });
  const known = new Map(doc.components.map((c) => [c.id, c.name]));
  const rows = inputs.rows.filter((r) => known.has(r.id));
  const chosen = rows.filter((r) => !left.includes(r.id));
  const row = (rowId: string, part: Partial<Row>) => set({ rows: inputs.rows.map((r) => (r.id === rowId ? { ...r, ...part } : r)) });
  const move = (rowId: string, by: number) => {
    const next = [...rows], k = next.findIndex((r) => r.id === rowId);
    [next[k], next[k + by]] = [next[k + by], next[k]];
    set({ rows: next });
  };
  const others = Object.keys(feeds).filter((s) => s !== source);
  const extraFeed = source && others.includes(second) ? feeds[second] : undefined;
  /** Neighbours that leave together form one product; the lightest of them carries its purity and recovery. */
  const groups = chosen.reduce<Row[][]>((all, r, k) => {
    if (k > 0 && joined.includes(chosen[k - 1].id)) all[all.length - 1].push(r); else all.push([r]);
    return all;
  }, []);
  const mixed = groups.length < chosen.length;
  // The engine couples two columns of three single products from one feed.
  const canCouple = chosen.length === 3 && !mixed && !extraFeed;
  const option = (key: string, o: Record<string, unknown> = {}) => t(`sequence_picker.${key}`, o);
  const sum = chosen.reduce((s, r) => s + (r.fraction ?? 0), 0);
  const share = (v: number | null) => v !== null && v > 0 && v < 1;
  const blocked = rows.length < MIN ? t("analysis.need_components", { count: MIN })
    : chosen.length < MIN || chosen.length > MAX ? name("choose", { min: MIN, max: MAX })
    : inputs[inputs.thermal] === null || !inputs.pressure || !inputs.molar_flow || chosen.some((r) => !r.fraction) ? name("feed_incomplete")
    : Math.abs(sum - 1) > 1e-6 ? name("not_one")
    : chosen.some((r) => !share(r.purity) || !share(r.recovery)) ? name("target_range")
    : groups.length < 2 ? option("one_product") : undefined;
  const running = session.state === "running";

  const start = () => {
    if (!client || blocked) return;
    const q = (value: number, unit: string) => ({ value, unit });
    const feed = { [inputs.thermal]: q(inputs[inputs.thermal]!, inputs.thermal === "temperature" ? "K" : "1"), pressure: q(inputs.pressure!, "Pa"),
        molar_flow: q(inputs.molar_flow!, "mol/s"), mole_fractions: Object.fromEntries(chosen.map((r) => [r.id, r.fraction!])) };
    const other = extraFeed && { ...(extraFeed.vapor_fraction && (!extraFeed.temperature || (extraFeed.vapor_fraction.value > 0 && extraFeed.vapor_fraction.value < 1))
      ? { vapor_fraction: extraFeed.vapor_fraction } : { temperature: extraFeed.temperature }), pressure: extraFeed.pressure, molar_flow: extraFeed.molar_flow,
      mole_fractions: Object.fromEntries(chosen.map((r) => [r.id, extraFeed.mole_fractions?.[r.id] ?? 0])) };
    void compare(id, client, doc, {
      components: chosen.map((r) => r.id),
      ...(other ? { feeds: [feed, other] } : { feed }),
      ...(mixed ? { product_groups: groups.map(([first, ...rest]) => ({ components: [first, ...rest].map((r) => r.id), purity: first.purity, recovery: first.recovery })) }
        : { targets: chosen.map((r) => ({ component: r.id, purity: r.purity, recovery: r.recovery })) }),
      ...(heat && canCouple ? { heat_integration: { donor: heat } } : {}),
      ...(inputs.column_pressure ? { pressure: inputs.column_pressure } : {}), reflux_ratio_factor: inputs.factor,
    }, inputs.costs);
  };
  const cell = (r: Row, key: "fraction" | "purity" | "recovery") => (
    <NumberCell label={`${known.get(r.id)} ${name(key)}`} value={r[key]} className="px-1" onCommit={(v) => row(r.id, { [key]: v })} />
  );
  const sequenceForm = (
    <div className="flex flex-col items-start gap-5 xl:flex-row">
      <form className="flex w-full shrink-0 flex-col gap-2.5 rounded-md border border-border bg-surface p-4 sm:w-[25rem]" onSubmit={(e) => { e.preventDefault(); start(); }}>
        {Object.keys(feeds).length > 0 && (
          <Choice label={name("feed_from")} value={source} options={[...Object.keys(feeds).map((s) => ({ value: s, label: s })), { value: "", label: name("own_values") }]}
            onChange={(s) => { setSource(s); if (feeds[s]) setInputs(fromStream(inputs, feeds[s])); }} />
        )}
        <Choice label={t("flowsheet.thermal_state")} value={inputs.thermal} onChange={(v) => set({ thermal: v as Thermal })}
          options={["vapor_fraction", "temperature"].map((v) => ({ value: v, label: t(`flowsheet.specs.${v}`) }))} />
        <QuantityField label={t(`flowsheet.specs.${inputs.thermal}`)} name={inputs.thermal} value={inputs[inputs.thermal] ?? undefined} onCommit={(v) => set({ [inputs.thermal]: v })} />
        <QuantityField label={name("feed_pressure")} name="pressure" value={inputs.pressure ?? undefined} onCommit={(v) => set({ pressure: v !== null && v > 0 ? v : null })} />
        <QuantityField label={t("flowsheet.specs.molar_flow")} name="molar_flow" value={inputs.molar_flow ?? undefined} onCommit={(v) => set({ molar_flow: v !== null && v > 0 ? v : null })} />
        <FieldHeading>{name("components")}</FieldHeading>
        {rows.length > 0 && (
          <div className="grid grid-cols-[repeat(3,minmax(0,1fr))_3rem] items-center gap-x-1 gap-y-1.5 text-xs text-muted sm:grid-cols-[minmax(0,1fr)_repeat(3,3.75rem)_3rem]">
            <span className="hidden sm:block" />{(["fraction", "purity", "recovery"] as const).map((k) => <span key={k} className="self-end text-right">{name(k)}</span>)}<span />
            {rows.map((r, k) => (
              <div key={r.id} className="contents">
                <label className="col-span-full flex min-w-0 items-center gap-1.5 text-sm text-text sm:col-span-1">
                  <input type="checkbox" className="shrink-0 accent-[var(--opd-accent)]" checked={!left.includes(r.id)}
                    onChange={(e) => setLeft(e.target.checked ? left.filter((x) => x !== r.id) : [...left, r.id])} />
                  <span className="min-w-0 break-words">{known.get(r.id)}</span>
                </label>
                {left.includes(r.id) ? <><span /><span /><span /></> : <>{cell(r, "fraction")}{cell(r, "purity")}{cell(r, "recovery")}</>}
                <span className="flex justify-end">
                  {([[-1, ArrowUp, "lighter"], [1, ArrowDown, "heavier"]] as const).map(([by, Icon, key]) => (
                    <button key={key} type="button" className="p-1 text-muted hover:text-text disabled:opacity-30" disabled={!rows[k + by]}
                      aria-label={name(key, { name: known.get(r.id) })} title={name(key, { name: known.get(r.id) })} onClick={() => move(r.id, by)}><Icon size={16} aria-hidden /></button>
                  ))}
                </span>
              </div>
            ))}
          </div>
        )}
        {chosen.length > 0 && (
          <div className="flex items-center justify-between">
            <span className={`num text-sm ${Math.abs(sum - 1) > 1e-6 ? "text-warn-text" : "text-muted"}`}>{t("flowsheet.sum", { sum: formatNumber(sum, i18n.resolvedLanguage, 4) })}</span>
            <Button type="button" variant="secondary" size="sm" disabled={sum <= 0 || Math.abs(sum - 1) < 1e-12}
              onClick={() => set({ rows: inputs.rows.map((r) => (chosen.includes(r) && r.fraction ? { ...r, fraction: r.fraction / sum } : r)) })}>{t("flowsheet.normalize")}</Button>
          </div>
        )}
        <p className="text-xs text-subtle">{name("order_help")}</p>
        <FieldHeading>{option("options")}</FieldHeading>
        {source && others.length > 0 && <Choice label={option("second_feed")} value={second} onChange={setSecond}
          options={[{ value: "", label: option("none") }, ...others.map((s) => ({ value: s, label: s }))]} />}
        {chosen.slice(0, -1).map((r, k) => (
          <label key={r.id} className="flex items-center gap-1.5 text-sm">
            <input type="checkbox" className="shrink-0 accent-[var(--opd-accent)]" checked={joined.includes(r.id)}
              onChange={(e) => setJoined(e.target.checked ? [...joined, r.id] : joined.filter((x) => x !== r.id))} />
            {option("together", { a: known.get(r.id), b: known.get(chosen[k + 1].id) })}
          </label>
        ))}
        {mixed && <p className="text-xs text-subtle">{option("together_help")}</p>}
        {canCouple && <Choice label={option("heat")} value={heat} onChange={(v) => setHeat(v as typeof heat)}
          options={[{ value: "", label: option("none") }, { value: "second", label: option("second_heats") }, { value: "first", label: option("first_heats") }]} />}
        {(extraFeed || mixed || (heat && canCouple)) && <p role="note" className="text-xs text-warn-text">{option("options_unproven")}</p>}
        <FieldHeading>{name("columns")}</FieldHeading>
        <QuantityField label={name("column_pressure")} name="pressure" value={inputs.column_pressure ?? inputs.pressure ?? undefined}
          onCommit={(v) => set({ column_pressure: v !== null && v > 0 ? v : null })} />
        <QuantityField label={name("reflux_factor")} name="number" value={inputs.factor} onCommit={(v) => v !== null && v > 1 && set({ factor: v })} />
        <p className="text-xs text-subtle">{name("columns_help")}</p>
        <FieldHeading>{name("costs")}</FieldHeading>
        <QuantityField label={name("operating_hours")} name="number" suffix="h" value={inputs.costs.operating_hours} onCommit={(v) => v !== null && v > 0 && v <= 8784 && cost({ operating_hours: v })} />
        <QuantityField label={name("capital_charge")} name="percent" value={inputs.costs.capital_charge * 100} onCommit={(v) => v !== null && v > 0 && cost({ capital_charge: v / 100 })} />
        <QuantityField label={name("uncertainty")} name="percent" value={inputs.costs.relative_uncertainty * 100} onCommit={(v) => v !== null && v > 0 && cost({ relative_uncertainty: v / 100 })} />
        <p className="text-xs text-subtle">{name("costs_help")}</p>
        {blocked && <p className="text-sm text-muted">{blocked}</p>}
        <div className="mt-1 flex justify-end gap-2">
          {running && session.step !== "search" && <Button type="button" variant="secondary" disabled={session.stopping} onClick={() => stop(id)}>{name(session.stopping ? "stopping" : "stop")}</Button>}
          <Button type="submit" disabled={status.state !== "ready" || running || !!blocked}>{name("compare")}</Button>
        </div>
      </form>
      <section className="flex w-full min-w-0 flex-1 flex-col gap-4">
        {session.state === "idle" && <p className="max-w-prose text-sm text-muted">{name("idle")}</p>}
        {session.state !== "idle" && <div aria-live="polite"><StepList session={session} /></div>}
        {session.state === "failed" && <p role="alert" className="text-sm text-error">{t("results.engine_error", { error: session.error })}</p>}
        {session.issues.length > 0 && <IssueList issues={session.issues} />}
        {session.comparison && session.report && <SequenceComparison comparison={session.comparison} report={session.report} />}
        {session.finished.includes("cost") && session.comparison?.candidates.some((c) => c.cost.status === "costed") && client && (
          <Improve session={session} onStart={(budget) => void improve(id, client, budget)} onStop={() => stop(id)} />
        )}
      </section>
    </div>
  );
  return (
    <>
      <div className="mb-2.5 w-full sm:w-[25rem] [&_select]:min-w-0 [&_select]:w-3/4">
        <Choice label={t("azeotrope_form.mode")} value={azeotrope ? "azeotrope" : "sequences"}
          options={[{ value: "sequences", label: name("title") }, { value: "azeotrope", label: t("azeotrope_form.choice") }]}
          onChange={(v) => setAzeotrope(v === "azeotrope")} />
      </div>
      {azeotrope ? <AzeotropeTool doc={doc} feeds={feeds} /> : sequenceForm}
    </>
  );
}
