import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import type { Flowsheet, StreamState } from "@/opd/types";
import { useDocuments } from "@/state/Documents";
import {
  columnFields, commonFields, solventFields, splitRequest, stripperFields, validSplitValue,
  type Split, type SplitInputs, type SplitRequest,
} from "./azeotropeRequest";
import { AzeotropeResultView, type SplitResult } from "./AzeotropeResult";
import { FieldHeading } from "./fields";
import { Choice } from "./shared";

const units: Record<string, string> = {
  pressure: "pressure", purity: "fraction", recovery: "fraction",
  solvent_temperature: "temperature", decanter_temperature: "temperature",
  recycle_rate: "molar_flow", makeup_rate: "molar_flow", distillate_rate: "molar_flow",
};

interface Screened {
  doc: Flowsheet;
  signature: string;
  screen: SplitResult;
  solved?: SplitResult;
}

export function AzeotropeTool({ doc, feeds }: { doc: Flowsheet; feeds: Record<string, StreamState> }) {
  const { t, i18n } = useTranslation();
  const { client, status } = useEngine();
  const desk = useDocuments();
  const [feed, setFeed] = useState("");
  const [input, setInput] = useState<SplitInputs>({ mode: "extractive", key: "", other: "", solvent: "", values: {}, columns: [{}, {}] });
  const [result, setResult] = useState<Screened>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const text = (key: string, options?: Record<string, unknown>) => t(`azeotrope_form.${key}`, options ?? {});
  const blank = { label: text("choose"), value: "" };
  const choices = doc.components.map(({ id, name }) => ({ value: id, label: name }));
  const names = Object.fromEntries(choices.map(({ value, label }) => [value, label]));
  const options = (...excluded: string[]) => [blank, ...choices.filter(({ value }) => !excluded.includes(value))];
  const extraction = input.mode === "extractive";
  const source = feeds[feed];
  const { request, blocked } = splitRequest(input, source, choices.map((c) => c.value));
  const signature = JSON.stringify(request) ?? "";
  const visible = result?.doc === doc && result.signature === signature ? result : undefined;
  const ready = status.state === "ready" && !!client && !busy;
  const solveAllowed = visible?.screen.status === "candidate" && visible.screen.ok;
  const reset = () => { setResult(undefined); setError(""); };
  const change = (part: Partial<SplitInputs>) => { reset(); setInput((old) => ({ ...old, ...part })); };
  const field = (key: string, index?: 0 | 1) => {
    const value = (index === undefined ? input.values : input.columns[index])[key];
    const existing: Record<string, string> = {
      feed_stage: "flowsheet.specs.feed_stage", reflux_ratio: "flowsheet.specs.reflux_ratio",
      boilup_ratio: "flowsheet.boilup_ratio", distillate_rate: "flowsheet.specs.distillate_rate",
    };
    const label = key === "stages" ? text(extraction ? "column_stages" : "stripper_stages")
      : existing[key] ? t(existing[key]) : text(key);
    const invalid = value !== undefined && !validSplitValue(key, value, input.mode);
    return <div key={key}>
      <QuantityField label={label} name={units[key] ?? "number"} field={key} value={value} onCommit={(v) => {
        reset();
        setInput((old) => {
          const values = { ...(index === undefined ? old.values : old.columns[index]), [key]: v ?? undefined };
          if (index === undefined) return { ...old, values };
          const columns = [...old.columns] as SplitInputs["columns"];
          columns[index] = values;
          return { ...old, columns };
        });
      }} />
      {invalid && <p className="text-xs text-warn-text">{text("invalid_value", { field: label })}</p>}
    </div>;
  };
  const run = async (snapshot: SplitRequest, solve: boolean) => {
    if (!client || !ready || (solve && !solveAllowed)) return;
    setBusy(true);
    setError("");
    if (!solve) setResult(undefined);
    try {
      const answer = await client.calculate("azeotrope_split", doc, { ...snapshot, solve }) as unknown as SplitResult;
      if (solve && visible) setResult({ ...visible, solved: answer });
      else setResult({ doc, signature, screen: answer });
    } catch (cause) {
      setError(String(cause));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex flex-col items-start gap-5 xl:flex-row">
      <form className="w-full min-w-0 shrink-0 rounded-md border border-border bg-surface p-4 sm:w-[25rem]"
        onSubmit={(e) => { e.preventDefault(); if (request) void run(request, false); }}>
        <fieldset disabled={busy} className="flex min-w-0 flex-col gap-2.5 [&_select]:min-w-0 [&_select]:max-w-[55%]">
          <Choice label={text("route")} value={input.mode} onChange={(mode) => change({ mode: mode as Split, columns: [{}, {}] })}
            options={[{ label: text("extractive"), value: "extractive" }, { label: text("decanter"), value: "decanter" }]} />
          <Choice label={t("analysis.sequences.feed_from")} value={feed} onChange={(v) => { reset(); setFeed(v); }}
            options={[blank, ...Object.keys(feeds).map((value) => ({ value, label: value }))]} />
          <Choice label={text(extraction ? "overhead_key" : "light_key")} value={input.key} onChange={(key) => change({ key })}
            options={options(input.other, extraction ? input.solvent : "")} />
          <Choice label={text("other_key")} value={input.other} onChange={(other) => change({ other })}
            options={options(input.key, extraction ? input.solvent : "")} />
          {extraction && <Choice label={text("solvent")} value={input.solvent} onChange={(solvent) => change({ solvent })}
            options={options(input.key, input.other)} />}
          {commonFields.map((key) => field(key))}
          {extraction ? solventFields.map((key) => field(key)) : field("decanter_temperature")}
          {([0, 1] as const).map((index) => <div key={index} className="flex min-w-0 flex-col gap-2.5">
            <FieldHeading>{text(extraction ? (index ? "recovery_column" : "solvent_column") : (index ? "heavy_column" : "light_column"))}</FieldHeading>
            {(extraction ? columnFields : stripperFields).map((key) => field(key, index))}
          </div>)}
          <p className="text-xs text-muted">{text("settings_help")}</p>
          {blocked && <p role="status" className="text-sm text-muted">{text(blocked)}</p>}
          <Button type="submit" className="self-end whitespace-normal" disabled={!ready || !request}>{text("check")}</Button>
        </fieldset>
      </form>
      <section aria-live="polite" className="flex w-full min-w-0 flex-1 flex-col gap-4">
        <p role="note" className="text-xs text-warn-text">{t("sequence_picker.unvalidated")}</p>
        {busy && <p className="text-sm text-muted">{t("run.running")}</p>}
        {error && <p role="alert" className="break-words text-sm text-error">{t("results.engine_error", { error })}</p>}
        {visible && request && <>
          <AzeotropeResultView {...visible} request={request} names={names}
            number={(v, digits) => formatNumber(v, i18n.resolvedLanguage, digits)}
            open={desk && ((candidate) => desk.open([candidate]))} />
          {solveAllowed && !visible.solved && <Button type="button" className="self-start" disabled={!ready}
            onClick={() => void run(request, true)}>{text("solve")}</Button>}
        </>}
      </section>
    </div>
  );
}
