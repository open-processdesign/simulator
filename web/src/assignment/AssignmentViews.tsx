import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { TFunction } from "i18next";
import { Check, GraduationCap, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import type { RunResults } from "@/state/RunProvider";
import { fileName } from "@/state/persistence";
import { shareUrl } from "@/state/share";
import { useUnits } from "@/units/UnitSetProvider";
import { downloadText } from "@/results/csv";
import {
  buildAssignment, checkTarget, listInputs, listTargets, resultValue,
  type InputRef, type TargetRef,
} from "./assignment";

const key = (r: InputRef | TargetRef) => `${r.kind}:${r.id}:${r.name}:${"component" in r ? r.component ?? "" : ""}`;

function quantityLabel(t: TFunction, name: string, component?: string): string {
  if (name === "mole_fraction") return `x ${component ?? ""}`;
  if (name === "mole_fractions") return t("flowsheet.composition");
  if (name.startsWith("split_")) return t("flowsheet.split_to", { port: t(`flowsheet.ports.${name.slice(6)}`) });
  return t(`flowsheet.specs.${name}`, { defaultValue: name });
}

export function refLabel(t: TFunction, r: InputRef | TargetRef): string {
  return `${r.id} · ${quantityLabel(t, r.name, "component" in r ? r.component : undefined)}`;
}

/** Under the top bar while an assignment is open (student view). */
export function AssignmentBanner() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const a = doc.assignment;
  if (!a) return null;
  return (
    <div role="region" aria-label={t("assignment.banner_label")} className="flex flex-col gap-1 border-b border-border bg-surface px-4 py-1.5 text-sm">
      <div className="flex items-center gap-2">
        <GraduationCap aria-hidden className="size-4 text-accent-strong" />
        <span className="font-medium">{t("assignment.banner", { title: a.title })}</span>
        <span className="text-muted">{t("assignment.banner_help", { n: a.inputs.length })}</span>
        <a href="#/results" className="ml-auto text-accent-strong hover:underline">{t("assignment.check_link")}</a>
      </div>
      {a.instructions && <p className="whitespace-pre-line text-muted">{a.instructions}</p>}
    </div>
  );
}

/** Results view: which checked results are within tolerance, without showing the answers. */
export function AssignmentCheck({ doc, results }: { doc: Flowsheet; results: RunResults | null }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const a = doc.assignment;
  const [status, setStatus] = useState<(boolean | null)[] | null>(null);

  useEffect(() => {
    if (!a || !results) { setStatus(null); return; }
    let alive = true;
    void Promise.all(a.targets.map(async (target) => {
      const found = resultValue(results, target);
      return found ? checkTarget(target, found.value) : null;
    })).then((s) => alive && setStatus(s));
    return () => { alive = false; };
  }, [a, results]);

  if (!a) return null;
  const passed = status?.filter((s) => s === true).length ?? 0;
  return (
    <section aria-labelledby="assignment-heading" className="flex flex-col gap-2 rounded-md border border-border bg-surface p-4">
      <h2 id="assignment-heading" className="flex items-center gap-2 text-base font-semibold">
        <GraduationCap aria-hidden className="size-4 text-accent-strong" />{t("assignment.check_title", { title: a.title })}
      </h2>
      {!results || !status ? (
        <p className="text-sm text-muted">{t("assignment.run_first")}</p>
      ) : (
        <>
          <p role="status" className={passed === a.targets.length ? "text-sm text-ok" : "text-sm text-muted"}>
            {t("assignment.summary", { passed, total: a.targets.length })}
          </p>
          <ul className="flex flex-col gap-1 text-sm">
            {a.targets.map((target, k) => {
              const found = resultValue(results, target);
              const kind = target.name === "mole_fraction" ? "fraction" : target.name;
              return (
                <li key={key(target)} className="flex items-center gap-2">
                  {status[k] ? <Check aria-hidden className="size-4 text-ok" /> : <X aria-hidden className="size-4 text-error" />}
                  <span className="flex-1">{refLabel(t, target)}</span>
                  {found && <span className="num text-muted">{formatNumber(units.toDisplay(kind, found.value), i18n.resolvedLanguage, units.digits(kind))} {units.unit(kind)}</span>}
                  <span className={status[k] ? "text-ok" : "text-error"}>
                    {status[k] ? t("assignment.ok") : found ? t("assignment.not_ok") : t("assignment.missing")}
                  </span>
                </li>
              );
            })}
          </ul>
          <p className="text-xs text-subtle">{t("assignment.tolerance_note")}</p>
        </>
      )}
    </section>
  );
}

/** Results view, for instructors: turn the solved process into an assignment file or link. */
export function AssignmentBuilder({ doc, results }: { doc: Flowsheet; results: RunResults }) {
  const { t } = useTranslation();
  const inputs = useMemo(() => listInputs(doc), [doc]);
  const targets = useMemo(() => listTargets(results, doc), [results, doc]);
  const [title, setTitle] = useState(doc.name);
  const [instructions, setInstructions] = useState("");
  const [tolerance, setTolerance] = useState(2);
  const [open, setOpen] = useState<Set<string>>(new Set());
  const [checked, setChecked] = useState<Set<string>>(new Set());
  const [link, setLink] = useState("");

  const toggle = (set: Set<string>, update: (s: Set<string>) => void, k: string) => {
    const next = new Set(set);
    if (next.has(k)) next.delete(k);
    else next.add(k);
    update(next);
    setLink("");
  };
  const build = () => buildAssignment(doc, results, {
    title: title.trim() || doc.name, instructions,
    inputs: inputs.filter((i) => open.has(key(i))),
    targets: targets.filter((r) => checked.has(key(r))),
    tolerance: tolerance / 100,
  });
  const ready = checked.size > 0 && tolerance > 0;

  return (
    <section aria-labelledby="assignment-make" className="rounded-md border border-border bg-surface p-4">
      <h2 id="assignment-make" className="flex items-center gap-2 text-base font-semibold">
        <GraduationCap aria-hidden className="size-4 text-accent-strong" />{t("assignment.make")}
      </h2>
      <div className="mt-3 flex flex-col gap-4 text-sm">
        <p className="text-muted">{t("assignment.make_intro")}</p>
        <label className="flex flex-col gap-1">
          <span className="text-muted">{t("assignment.title_label")}</span>
          <input value={title} onChange={(e) => setTitle(e.target.value)} className="h-8 rounded-sm border border-border-strong bg-surface px-2" />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted">{t("assignment.instructions_label")}</span>
          <textarea value={instructions} onChange={(e) => setInstructions(e.target.value)} rows={3}
            className="rounded-sm border border-border-strong bg-surface px-2 py-1" />
        </label>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <fieldset className="flex flex-col gap-1">
            <legend className="font-semibold">{t("assignment.inputs_label")}</legend>
            <p className="text-xs text-muted">{t("assignment.inputs_help")}</p>
            <div className="max-h-64 overflow-y-auto rounded-sm border border-border p-2">
              {inputs.map((i) => (
                <label key={key(i)} className="flex min-h-6 items-center gap-2">
                  <input type="checkbox" checked={open.has(key(i))} onChange={() => toggle(open, setOpen, key(i))} className="accent-[var(--opd-accent)]" />
                  <span className="num">{refLabel(t, i)}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <fieldset className="flex flex-col gap-1">
            <legend className="font-semibold">{t("assignment.targets_label")}</legend>
            <p className="text-xs text-muted">{t("assignment.targets_help")}</p>
            <div className="max-h-64 overflow-y-auto rounded-sm border border-border p-2">
              {targets.map((r) => (
                <label key={key(r)} className="flex min-h-6 items-center gap-2">
                  <input type="checkbox" checked={checked.has(key(r))} onChange={() => toggle(checked, setChecked, key(r))} className="accent-[var(--opd-accent)]" />
                  <span className="num">{refLabel(t, r)}</span>
                </label>
              ))}
            </div>
          </fieldset>
        </div>
        <label className="flex items-center gap-2">
          <span className="text-muted">{t("assignment.tolerance_label")}</span>
          <input type="number" min={0.1} step={0.5} value={tolerance} onChange={(e) => setTolerance(Number(e.target.value))}
            className="num h-7 w-20 rounded-sm border border-border-strong bg-surface px-2 text-right" />
          <span className="text-muted">%</span>
        </label>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" disabled={!ready} onClick={async () => {
            const student = await build();
            downloadText(JSON.stringify(student, null, 2) + "\n", fileName(doc).replace(/\.opd\.json$/, "-assignment.opd.json"), "application/json");
          }}>{t("assignment.save")}</Button>
          <Button size="sm" variant="secondary" disabled={!ready} onClick={async () => {
            const url = await shareUrl(await build(), "copy", window.location.href);
            setLink(url);
            await navigator.clipboard?.writeText(url).catch(() => {});
          }}>{t("assignment.copy_link")}</Button>
          {!ready && <span className="text-xs text-muted">{t("assignment.pick_target")}</span>}
        </div>
        {link && (
          <input readOnly aria-label={t("assignment.link_label")} value={link} onFocus={(e) => e.target.select()}
            className="num w-full rounded-sm border border-border bg-surface-muted px-2 py-1 text-xs" />
        )}
        <p className="text-xs text-subtle">{t("assignment.privacy")}</p>
      </div>
    </section>
  );
}
